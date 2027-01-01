"""What a fund holds and how each stock in it screens. It gives no verdict on the fund. docs/ETFS.md."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Callable, Dict, List, Mapping, Optional, Union

from sharia_screener.datasources.fund_holdings import FundHoldings, FundReport, Holding, weights_agree
from sharia_screener.datasources.security_ids import SecurityIds
from sharia_screener.exceptions import ConfigurationError, ValidationError
from sharia_screener.market_cap_history import Unknown
from sharia_screener.models import ScreeningResult
from sharia_screener.providers.base import DataProvider
from sharia_screener.screening import ScreenEngine

STATUSES = ("compliant", "non_compliant", "unknown")
Ruling = Union[ScreeningResult, str]
KnownRulings = Union[Mapping[str, Ruling], Callable[[str], Optional[Ruling]]]

# Filed as common stock, but a right to a later payment or purchase, not a share of the company.
_NOT_A_SHARE = re.compile(r"\b(WARRANTS?|WTS|RIGHTS?|RTS)\b|.\bCVR\b")


@dataclass
class FundHolding:
    name: str
    kind: str  # "stock", "debt", "cash_fund", "derivative"...: fund_holdings._kind
    value: Optional[Decimal]
    weight: Optional[Decimal]  # percent of the fund's net assets
    filed_weight: Optional[Decimal]
    cusip: str = ""
    isin: str = ""
    ticker: str = ""
    cik: str = ""
    matched_by: str = ""
    status: str = ""  # one of STATUSES for a stock; "" for anything else, which is not screened
    reason: str = ""  # why the status is unknown
    reason_codes: List[str] = field(default_factory=list)
    on_loan: Optional[Decimal] = Decimal(0)  # value lent out; None when lent but not stated
    cash_collateral: bool = False
    notional: Optional[Decimal] = None


@dataclass
class FundResult:
    """Weights are percents of net assets. stocks, other_holdings and not_in_holdings add up to 100."""
    ticker: str
    name: str
    cik: str
    series_id: str
    report_date: date
    filed: date
    filing_url: str
    net_assets: Decimal
    holdings_count: int
    stocks: Dict[str, Decimal]  # weight per status
    other_holdings: Dict[str, Decimal]  # weight per kind
    holdings_weight: Decimal
    not_in_holdings: Decimal  # cash and receivables less liabilities; negative when these are larger
    cash: Optional[Decimal]  # the part of not_in_holdings the filing calls cash
    stocks_not_screened: int
    # True: every listed holding is a stock that passed. False: a stock in it failed.
    # None: neither can be said. Not a ruling on the fund.
    fully_compliant: Optional[bool]
    not_shown_compliant: List[str]  # what else, beside failed stocks, stands against fully_compliant
    on_loan: Optional[Decimal]  # weight lent out; None when the filing leaves an amount out
    cash_collateral: Decimal
    derivative_notional: Optional[Decimal]  # as a percent; None when a derivative gives none in US dollars
    notes: List[str]
    holdings: List[FundHolding]  # largest first
    rulings: Dict[str, ScreeningResult] = field(default_factory=dict)  # by ticker, for the stocks screened


def screen_fund(
    ticker: str,
    provider: DataProvider,
    *,
    max_stocks: Optional[int] = None,
    known: Optional[KnownRulings] = None,
    profile: Optional[str] = None,
    rulings: Optional[Mapping[str, str]] = None,
    company_reviews: Optional[Mapping[str, dict]] = None,
    funds: Optional[FundHoldings] = None,
    ids: Optional[SecurityIds] = None,
) -> FundResult:
    """The fund's holdings from its latest Form N-PORT, with the ruling of each stock.

    max_stocks screens only the largest stocks (0 for none). known gives rulings you already
    have, by ticker: a mapping or a function, of ScreeningResults or their status; they do not
    count towards max_stocks. The other options are those of screen_ticker."""
    if max_stocks is not None and (isinstance(max_stocks, bool) or not isinstance(max_stocks, int) or max_stocks < 0):
        raise ValidationError(f"max_stocks must be a whole number of at least 0, got {max_stocks!r}")
    sec = getattr(provider, "sec", None)
    if sec is None and (funds is None or ids is None):
        raise ConfigurationError("A fund's holdings come from the SEC; use UnifiedProvider (--provider unified)")
    engine = ScreenEngine(provider=provider, profile=profile, rulings=rulings, company_reviews=company_reviews)
    funds = funds or FundHoldings(sec)
    ids = ids or SecurityIds(sec, funds)
    report = funds.latest(ticker)
    largest = sorted(report.holdings, key=lambda h: h.weight or Decimal(0), reverse=True)
    holdings = [_identified(h, ids) for h in largest]
    screened = _rule(holdings, engine, known, max_stocks)
    return _result(ticker.strip().upper(), report, holdings, screened)


def _identified(h: Holding, ids: SecurityIds) -> FundHolding:
    row = FundHolding(h.name or h.title, h.kind, h.value, h.weight, h.filed_weight, h.cusip, h.isin,
                      on_loan=h.on_loan, cash_collateral=h.cash_collateral, notional=h.notional)
    if h.kind != "stock":
        return row
    row.status = "unknown"
    if not weights_agree(h):
        row.reason = "the filing's value and percentage for it are missing or disagree"
    elif not h.long:
        row.reason = "the filing does not say whether the fund owns it or sold it short"
    elif _NOT_A_SHARE.search(h.title.upper()):
        row.reason = f"a right or warrant, not a share: {h.title}"
    else:
        try:
            found = ids.find(h.cusip, h.isin)
        except Unknown as exc:
            row.reason = str(exc)
        else:
            row.ticker, row.cik, row.matched_by = found.ticker, found.cik, found.source
    return row


def _lookup(known: Optional[KnownRulings], ticker: str) -> Optional[Ruling]:
    if known is None:
        return None
    ruling = known(ticker) if callable(known) else known.get(ticker)
    status = ruling.status if isinstance(ruling, ScreeningResult) else ruling
    if status not in (None, "insufficient_data", *STATUSES):
        raise ValidationError(f"The known ruling for {ticker} is not a screening status: {status!r}")
    return ruling


def _rule(holdings: list, engine: ScreenEngine, known: Optional[KnownRulings], limit: Optional[int]) -> dict:
    found: dict = {}
    screened: dict = {}
    for row in holdings:
        if not row.ticker:
            continue
        if row.ticker not in found:
            ruling = _lookup(known, row.ticker)
            if ruling is None and (limit is None or len(screened) < limit):
                ruling = screened[row.ticker] = engine.screen(row.ticker, fail_on_insufficient_data=False)
            found[row.ticker] = ruling
        ruling = found[row.ticker]
        if ruling is None:
            row.reason = "not screened: beyond max_stocks"
            continue
        status = ruling if isinstance(ruling, str) else ruling.status
        row.reason_codes = [] if isinstance(ruling, str) else list(ruling.reason_codes)
        row.status = status if status in STATUSES else "unknown"
        if row.status == "unknown":
            row.reason = "its screening lacks data"
    return screened


def _result(ticker: str, report: FundReport, holdings: list, screened: dict) -> FundResult:
    def percent(amounts) -> Decimal:
        total = sum(amounts, Decimal(0))
        return total / report.net_assets * 100 if total else Decimal(0)  # a zero divided prints as 0E+2

    def weight(rows) -> Decimal:
        return percent(r.value for r in rows if r.value is not None)

    def share(amounts) -> Optional[Decimal]:
        amounts = list(amounts)
        return None if None in amounts else percent(amounts)

    stocks = [r for r in holdings if r.kind == "stock"]
    others = [r for r in holdings if r.kind != "stock"]
    total = weight(holdings)
    skipped = sum(r.reason.startswith("not screened") for r in stocks)
    against = _against(report, stocks, others)
    failed = any(r.status == "non_compliant" for r in stocks)
    derivatives = [r.notional for r in others if r.kind == "derivative"]
    notes = [f"Holdings as of {report.report_date}, filed {report.filed}; the fund may have changed since."]
    if report.final:
        notes.append("The fund marked this as its final filing.")
    missing = sum(r.value is None for r in holdings)
    if missing:
        notes.append(f"{missing} holdings have no value in the filing, so their weight is in not_in_holdings.")
    odd = [r.name for r in holdings if r.value is not None and not weights_agree(r)]
    if odd:
        notes.append("The filing's percentage disagrees with its value for: " + ", ".join(odd)
                     + ". Weights here come from the values.")
    if derivatives:
        notes.append("A derivative's weight is its gain or loss so far; derivative_notional is what it stands for.")
    return FundResult(
        ticker=ticker, name=report.name, cik=report.cik, series_id=report.series_id, report_date=report.report_date,
        filed=report.filed, filing_url=report.url, net_assets=report.net_assets, holdings_count=len(holdings),
        stocks={s: weight(r for r in stocks if r.status == s) for s in STATUSES},
        other_holdings={k: weight(r for r in others if r.kind == k) for k in sorted({r.kind for r in others})},
        holdings_weight=total, not_in_holdings=100 - total,
        cash=None if report.cash is None else report.cash / report.net_assets * 100,
        stocks_not_screened=skipped, fully_compliant=False if failed else (None if against else True),
        not_shown_compliant=against, on_loan=share(r.on_loan for r in holdings),
        cash_collateral=weight(r for r in holdings if r.cash_collateral),
        derivative_notional=share(derivatives),
        notes=notes, holdings=holdings, rulings=screened,
    )


def _against(report: FundReport, stocks: list, others: list) -> List[str]:
    against = []
    unknown = sum(r.status == "unknown" for r in stocks)
    if unknown:
        against.append(f"{unknown} stocks are unknown")
    if others:
        against.append("it holds things that are not screened: " + ", ".join(sorted({r.kind for r in others})))
    if any(r.on_loan != 0 for r in stocks + others):
        against.append("it lends out securities")
    if report.borrowed != 0:
        against.append("it borrows" if report.borrowed else "the filing leaves out what it borrows")
    if report.unnamed_securities != 0:
        against.append("it does not name all its securities")
    if not stocks:
        against.append("it lists no stocks")
    return against
