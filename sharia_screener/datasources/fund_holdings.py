"""What a fund holds, from its latest public Form N-PORT at the SEC. docs/ETFS.md.

Mutual funds, ETFs and the older unit trusts (SPY, DIA) file it. A commodity trust such as
GLD does not, and nothing here is assumed about it.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError

FUND_TICKERS_URL = "https://www.sec.gov/files/company_tickers_mf.json"
# The one SEC list of filings by series; a registrant's own list mixes all its funds.
FILINGS_URL = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={id}&type=NPORT-P&count=20&output=atom"
_ATOM = "{http://www.w3.org/2005/Atom}"
_NPORT = "{http://www.sec.gov/edgar/nport}"
_DERIVATIVES = {"DCO", "DCR", "DE", "DFE", "DIR", "DO"}
_FUND_ISSUERS = {"RF", "PF"}  # registered fund, private fund
_PERCENT_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class Holding:
    name: str
    title: str
    cusip: str  # "" when the filing gives none, as for lei and isin
    isin: str
    lei: str
    value: Optional[Decimal]  # US dollars; negative for a liability
    weight: Optional[Decimal]  # percent of net assets, from the value
    filed_weight: Optional[Decimal]  # the filing's own percentage
    kind: str
    asset_category: str
    issuer_category: str
    long: bool
    on_loan: Optional[Decimal]  # value lent out, in US dollars; None when lent but not stated
    cash_collateral: bool  # bought with the cash received for shares on loan
    notional: Optional[Decimal]  # a derivative's, when given in US dollars


@dataclass(frozen=True)
class FundReport:
    name: str
    cik: str
    series_id: str  # "" for a unit trust, which has no series
    report_date: date
    filed: date
    url: str
    net_assets: Decimal
    cash: Optional[Decimal]  # cash the holdings do not list
    borrowed: Optional[Decimal]  # None when the filing leaves a line out
    unnamed_securities: Optional[Decimal]  # "miscellaneous securities", a sum without names
    final: bool
    holdings: tuple


def weights_agree(holding) -> bool:
    """Whether the filing's percentage is that of its value. Kizilbuk in SPRE's: $0.03 and -1.41%."""
    return (holding.weight is not None and holding.filed_weight is not None
            and abs(holding.weight - holding.filed_weight) <= _PERCENT_TOLERANCE)


def _text(item, name: str) -> str:
    text = (item.findtext(_NPORT + name) or "").strip()
    return "" if text.upper() == "N/A" else text


def _number(text: Optional[str]) -> Optional[Decimal]:
    try:
        value = Decimal((text or "").strip())
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _category(item, name: str) -> str:
    """assetCat or issuerCat, which the form moves to an attribute when the filer chose "other"."""
    given = item.find(f"{_NPORT}{name[:-3]}Conditional")
    return _text(item, name) or (given.get(name, "") if given is not None else "")


def _kind(asset: str, issuer: str, payoff: str) -> str:
    if asset in _DERIVATIVES:
        return "derivative"
    if payoff == "Short":
        return "short_position"
    if asset == "STIV":
        return "cash_fund" if issuer in _FUND_ISSUERS else "short_term_investment"
    if issuer in _FUND_ISSUERS:
        return "fund"
    if asset in ("DBT", "LON") or asset.startswith("ABS"):
        return "debt"
    return {"EC": "stock", "EP": "preferred_stock", "RA": "repurchase_agreement", "SN": "structured_note",
            "COMM": "commodity", "RE": "real_estate"}.get(asset, "other")


def _cusip(text: str) -> str:
    return "" if not text.strip("0") else text.upper()


def _notional(item) -> Optional[Decimal]:
    parts = item.find(_NPORT + "derivativeInfo")
    for part in parts if parts is not None else ():
        if _text(part, "curCd") == "USD":
            return _number(_text(part, "notionalAmt"))
    return None


def _holding(item, net_assets: Decimal) -> Holding:
    value = _number(_text(item, "valUSD"))
    asset, issuer, payoff = _category(item, "assetCat"), _category(item, "issuerCat"), _text(item, "payoffProfile")
    isin = item.find(f"{_NPORT}identifiers/{_NPORT}isin")
    flags = {key: flag for part in item.iter() for key, flag in part.attrib.items()}
    return Holding(
        name=_text(item, "name"), title=_text(item, "title"), cusip=_cusip(_text(item, "cusip")),
        isin=isin.get("value", "").strip().upper() if isin is not None else "", lei=_text(item, "lei"),
        value=value, weight=None if value is None else value / net_assets * 100,
        filed_weight=_number(_text(item, "pctVal")), kind=_kind(asset, issuer, payoff),
        asset_category=asset, issuer_category=issuer, long=payoff == "Long",
        on_loan=_number(flags.get("loanVal")) if flags.get("isLoanByFund") == "Y" else Decimal(0),
        cash_collateral=flags.get("isCashCollateral") == "Y",
        notional=_notional(item),
    )


def parse_report(body: bytes, url: str, filed: date) -> FundReport:
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise UpstreamDataError(f"SEC Form N-PORT could not be parsed: {url}") from exc
    general, fund = root.find(f"{_NPORT}formData/{_NPORT}genInfo"), root.find(f"{_NPORT}formData/{_NPORT}fundInfo")
    net_assets = None if fund is None else _number(_text(fund, "netAssets"))
    if general is None or not net_assets or net_assets < 0 or not _text(general, "repPdDate"):
        raise UpstreamDataError(f"SEC Form N-PORT lacks its report date or net assets: {url}")
    loans = [_number(line.text) for line in fund if line.tag.startswith(_NPORT + "amtPay")]
    return FundReport(
        name=_text(general, "seriesName") or _text(general, "regName"), cik=str(int(_text(general, "regCik") or 0)),
        series_id=_text(general, "seriesId"), report_date=date.fromisoformat(_text(general, "repPdDate")),
        filed=filed, url=url, net_assets=net_assets, cash=_number(_text(fund, "cshNotRptdInCorD")),
        borrowed=sum(loans, Decimal(0)) if loans and None not in loans else None,
        unnamed_securities=_number(_text(fund, "assetsAttrMiscSec")), final=_text(general, "isFinalFiling") == "Y",
        holdings=tuple(_holding(item, net_assets) for item in root.iter(_NPORT + "invstOrSec")),
    )


class FundHoldings:
    def __init__(self, sec):
        self.sec = sec
        self._series: Optional[dict] = None
        self._reports: dict = {}

    def _series_of(self, ticker: str) -> str:
        if self._series is None:
            data = self.sec._fetch_json(FUND_TICKERS_URL)
            at = {name: n for n, name in enumerate(data["fields"])}
            self._series = {row[at["symbol"]].upper(): row[at["seriesId"]] for row in data["data"] if row[at["symbol"]]}
        return self._series.get(ticker, "")

    def latest(self, ticker: str) -> FundReport:
        ticker = ticker.strip().upper()
        if ticker not in self._reports:
            self._reports[ticker] = self._load(ticker)
        return self._reports[ticker]

    def _load(self, ticker: str) -> FundReport:
        series = self._series_of(ticker)
        cik = "" if series else self.sec._get_cik(ticker)
        if not series and not cik:
            raise UpstreamDataError(f"{ticker} is in neither of the SEC's lists of fund and company tickers")
        reports = []
        for form, filed, base in self._filings(series or cik):
            url = base + "primary_doc.xml"
            reports.append(parse_report(self.sec._fetch_bytes(url), url, filed))
            # An amendment may correct an older report than the latest one, so the original is read too.
            if form == "NPORT-P":
                break
        if not reports:
            raise UpstreamDataError(f"The SEC has no Form N-PORT for {ticker}; its holdings are unknown")
        report = max(reports, key=lambda r: (r.report_date, r.filed))
        # A registrant found by its own ticker must be a single fund, or the ticker does not say which.
        if report.series_id != series or (cik and int(report.cik) != int(cik)):
            raise UpstreamDataError(f"The SEC's Form N-PORT found for {ticker} is another fund's: {report.url}")
        return report

    def _filings(self, fund: str):
        """(form, filing date, folder) of each public N-PORT, newest first."""
        try:
            feed = ET.fromstring(self.sec._fetch_bytes(FILINGS_URL.format(id=fund)))
        except ET.ParseError as exc:
            raise UpstreamDataError(f"The SEC's list of filings for {fund} could not be read") from exc
        for entry in feed.iter(_ATOM + "content"):
            form, filed, link = (entry.findtext(_ATOM + n) or "" for n in ("filing-type", "filing-date", "filing-href"))
            if form in ("NPORT-P", "NPORT-P/A"):
                yield form, date.fromisoformat(filed), link.rsplit("/", 1)[0] + "/"
