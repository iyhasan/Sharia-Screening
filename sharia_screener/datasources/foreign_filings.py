"""Foreign companies that report to the SEC on forms 20-F, 40-F and 6-K.

Three things differ from a US filer: the statements may be under IFRS (ifrs_statements.py)
and in another currency (currency.py), and the listed security may be a depositary share
for some number of shares (depositary_receipts.py). docs/ESTIMATES.md section 7.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sharia_screener import market_cap_history as history
from sharia_screener.datasources import balance_sheet, currency, depositary_receipts, ifrs_statements
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.datasources.sec_xbrl_source import FOREIGN_ANNUAL_FORMS, SecXbrlSource
from sharia_screener.datasources.yfinance_source import YFinanceSource
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import Financials, ShareClasses

# The filed count over the filed ratio may differ from Yahoo's count by at most this much.
# The two dates are up to a year apart, so buybacks and new shares move it a little; a wrong
# ratio or a missing share class moves it far more.
COUNT_TOLERANCE = Decimal("0.10")
_HISTORY_MARGIN = timedelta(days=history.SHARE_COUNT_MAX_AGE_DAYS + history.PRICE_LOOKBACK_DAYS)


def _with_whole_debt_only(sec_fin: dict) -> dict:
    """us-gaap figures with the debt unknown unless a tag totals the long-term debt.

    Foreign filers often put borrowings under their own tags, which companyfacts leaves out:
    Alibaba's convertible notes are tagged as such, its larger bank borrowings and senior
    notes are not.
    """
    if sec_fin.get("interest_bearing_debt") is None:
        return sec_fin
    concepts = balance_sheet.tag_table()["debt"]["concepts"]
    components = sec_fin["debt_components"]
    # A part got by subtraction is named "total - known part".
    read = [concepts[tag.split(" - ")[0]] for tag, _ in components]
    if any(c["level"] == "total" and "long_term_noncurrent" in c["cells"] for c in read):
        return sec_fin
    named = ", ".join(f"{tag} {value}" for tag, value in components) or "none"
    problem = f"the debt tags read ({named}) give no total of long-term debt, so other debt may be left out"
    return {**sec_fin, "interest_bearing_debt": None, "finance_leases": None, "debt_problem": problem}


class ForeignFilings:
    def __init__(self, sec: SecXbrlSource, filings: SecFilingSource, yf: YFinanceSource):
        self.sec, self.filings, self.yf = sec, filings, yf

    def annual(self, ticker: str):
        """The latest annual filing when it is a foreign company's form, else None."""
        filing = self.filings.latest_annual_filing(ticker)
        return filing if filing and filing.form in FOREIGN_ANNUAL_FORMS else None

    def _ifrs(self, ticker: str) -> tuple:
        """(annual filing, filing with the latest balance sheet) of an IFRS filer, else (None, None).

        The latest annual filing's own total assets decide: a company that changed from
        US GAAP (Honda, Toyota) still has its old us-gaap figures in companyfacts, and the
        two are never mixed.
        """
        annual = self.annual(ticker)
        unit = annual and ifrs_statements.total_assets_currency(annual)
        if not unit:
            return None, None
        interims = self.filings.foreign_interims(ticker, annual.report_date)
        return annual, next((f for f in interims if ifrs_statements.total_assets_currency(f) == unit), annual)

    def statements(self, ticker: str, sec_fin: dict) -> dict:
        """The figures from the filings themselves for an IFRS filer, else companyfacts' as given."""
        try:
            self.annual(ticker)
        except UpstreamDataError:
            return sec_fin  # noted where the share count is read; companyfacts holds no current IFRS figure
        annual, latest = self._ifrs(ticker)
        if annual is None:
            return _with_whole_debt_only(sec_fin) if self.annual(ticker) else sec_fin
        return ifrs_statements.figures(annual, latest, self.filings.calculation_linkbases(latest))

    def in_usd(self, sec_fin: dict) -> tuple:
        """The SEC figures in US dollars, and the rate they were converted at.

        No rate is needed for US dollar statements; without one the figures stay as filed.
        """
        unit, day = sec_fin.get("statement_currency"), sec_fin.get("balance_sheet_date")
        if unit in (None, currency.USD) or day is None:
            return sec_fin, None
        rate = currency.usd_rate(self.yf, unit, date.fromisoformat(day))
        return (sec_fin if rate.problem else currency.to_usd(sec_fin, rate)), rate

    def _counts(self, ticker: str, filing) -> tuple:
        """Counts in listed securities, with the ratio, its source and notes."""
        ratio, source = depositary_receipts.shares_per_listed(filing, ticker)
        if ratio is None:
            raise history.Unknown(source)
        counts, notes, problems = {}, [], []
        _, latest = self._ifrs(ticker)
        for source_filing in [filing] + ([latest] if latest and latest is not filing else []):
            shares = depositary_receipts.ordinary_shares(source_filing, source_filing.report_date)
            if shares.count is None:
                problems.append(shares.problem)
                continue
            on = date.fromisoformat(shares.as_of)
            filed = self.filings.filing_date(ticker, source_filing.accession)
            counts[on] = history.ShareCount(on, shares.count, filed or date.max, shares.notes[0])
            notes += shares.notes
        # companyfacts keeps only figures without a class, so with classes it could hold just one of them.
        if not any(f.dimensions for f in filing.facts if f.concept == "dei:EntityCommonStockSharesOutstanding"
                   and "dei:LegalEntityAxis" not in f.dims()):
            for count in history.sec_share_counts(self.sec.get_company_facts(ticker) or {}):
                if "balance sheet" in count.source and count.day >= date.fromisoformat(filing.report_date):
                    counts[count.day] = count
        if not counts:
            raise history.Unknown("; ".join(problems))
        listed = [history.ShareCount(c.day, c.shares / ratio, c.filed, f"{c.source}, divided by {ratio} "
                                     f"shares per {ticker.upper()} ({source})") for c in counts.values()]
        return listed, ratio, source, notes

    def _checked(self, ticker: str, count, splits: list) -> None:
        implied = self.yf.get_market_data(ticker).get("shares_outstanding")
        if not implied:
            raise history.Unknown("Yahoo gives no share count to check the filed count and ratio against")
        filed = count.shares * history.split_factor_after(splits, count.day)
        if abs(filed / implied - 1) > COUNT_TOLERANCE:
            raise history.Unknown(
                f"the filed count comes to {filed:.0f} {ticker.upper()} shares but Yahoo's is {implied:.0f}, more than "
                f"{COUNT_TOLERANCE:.0%} apart: a share class, or the ratio of shares to one listed share, may be wrong")

    def share_counts(self, ticker: str, filing, notes: list) -> tuple:
        """(count, ShareClasses) in units of the listed security, for the per-share purification amount."""
        try:
            listed, ratio, source, found = self._counts(ticker, filing)
            count = max(listed, key=lambda c: c.day)
            _, splits = self.yf.get_price_history(ticker, count.day, date.today())
            self._checked(ticker, count, splits)
        except (history.Unknown, UpstreamDataError) as exc:
            notes.append(f"shares_outstanding: no filed count could be used ({exc})")
            return None, ShareClasses([], None, None, None, str(exc))
        notes.extend(found)
        notes.append(f"shares_outstanding is in {ticker.upper()} shares, each standing for {ratio} ordinary "
                     f"share(s): {source}")
        total = count.shares * history.split_factor_after(splits, count.day)
        return total, ShareClasses([], total, None, Decimal("1"))

    def market_cap(self, ticker: str, method: str, financials: Financials, today: date) -> Optional[dict]:
        """As MarketCapSource.market_cap, for a foreign filer; None for any other."""
        try:
            filing = self.annual(ticker)
            if filing is None:
                return None
            if method != "statement_date":
                raise history.Unknown(f"market_cap_date={method} is not computed for a company that files 20-F or "
                                      "40-F: its share counts across the window are not read")
            day = financials.balance_sheet_date
            if day is None:
                raise history.Unknown("the balance-sheet date is unknown")
            closes, splits = self.yf.get_price_history(ticker, day - _HISTORY_MARGIN, today)
            listed, ratio, source, _ = self._counts(ticker, filing)
            counts = history.unambiguous_counts(listed, splits)
            basis = history.on_date(day, closes, counts, splits)
            self._checked(ticker, history.count_on_or_before(counts, day), splits)
            basis["shares"]["ordinary_shares_per_listed_share"] = ratio
            basis["shares"]["ratio_source"] = source
            return {"method": method, **basis, "unknown_reason": None}
        except (history.Unknown, UpstreamDataError) as exc:
            return {"method": method, "value": None, "unknown_reason": str(exc)}
