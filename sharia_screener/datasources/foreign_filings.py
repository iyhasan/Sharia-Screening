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
from sharia_screener.datasources import currency, depositary_receipts, ifrs_statements
from sharia_screener.datasources.market_cap_source import has_closes_as_traded, on_statement_date
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.datasources.sec_xbrl_source import FOREIGN_ANNUAL_FORMS, SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import Financials, ShareClasses

# The filed count may differ by at most this much from the average count the company divides its
# earnings by. Buybacks and new shares move it a little; a missing share class far more.
COUNT_TOLERANCE = Decimal("0.10")
_HISTORY_MARGIN = timedelta(days=history.SHARE_COUNT_MAX_AGE_DAYS + history.PRICE_LOOKBACK_DAYS)


_AVERAGE_SHARES = (("ifrs-full", "WeightedAverageShares"), ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic"),
                   ("us-gaap", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"),
                   ("ifrs-full", "AdjustedWeightedAverageShares"))


def _average_shares(company_facts: dict, day: date) -> Optional[Decimal]:
    """The basic average share count of the latest period ending within a year of `day`."""
    for taxonomy, tag in _AVERAGE_SHARES:
        units = company_facts.get("facts", {}).get(taxonomy, {}).get(tag, {}).get("units", {})
        entries = [e for e in units.get("shares", []) if e.get("val") and abs((date.fromisoformat(e["end"]) - day).days) <= 366]
        if entries:
            return Decimal(str(max(entries, key=lambda e: (e["end"], e["filed"]))["val"]))
    return None


class ForeignFilings:
    def __init__(self, sec: SecXbrlSource, filings: SecFilingSource, prices, rates):
        self.sec, self.filings, self.prices, self.rates = sec, filings, prices, rates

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
            return sec_fin
        return ifrs_statements.figures(annual, latest, self.filings.calculation_linkbases(latest))

    def in_usd(self, sec_fin: dict) -> tuple:
        """The SEC figures in US dollars, and the rate they were converted at.

        No rate is needed for US dollar statements; without one the figures stay as filed.
        """
        unit, day = sec_fin.get("statement_currency"), sec_fin.get("balance_sheet_date")
        if unit in (None, currency.USD) or day is None:
            return sec_fin, None
        rate = currency.usd_rate(self.rates, unit, date.fromisoformat(day))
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

    def _checked(self, ticker: str, count, ratio: Decimal) -> None:
        """Refuses a count that is far from the filer's own average for earnings per share."""
        average = _average_shares(self.sec.get_company_facts(ticker) or {}, count.day)
        if average is None:
            raise history.Unknown("the filings give no average share count to check the filed count against")
        ordinary = count.shares * ratio
        if abs(ordinary / average - 1) > COUNT_TOLERANCE:
            raise history.Unknown(
                f"the filed count is {ordinary:.0f} ordinary shares but earnings per share are worked out on "
                f"{average:.0f}, more than {COUNT_TOLERANCE:.0%} apart: a share class may be missing")

    def _splits_since(self, ticker: str, start: date, count_day: date) -> Decimal:
        """What today's listed count is of the filed one; a split no source dates makes it unknown."""
        if not has_closes_as_traded(self.prices):
            _, splits = self.prices.get_price_history(ticker, count_day, date.today())
            return history.split_factor_after(splits, count_day)
        moves = history.split_like_moves(self.prices.closes(ticker, start, date.today()))
        if moves:
            raise history.Unknown(f"the price moved between {moves[0][0]} and {moves[0][1]} as a share split or a "
                                  "change of the depositary ratio would move it")
        return Decimal("1")

    def share_counts(self, ticker: str, filing, notes: list) -> tuple:
        """(count, ShareClasses) in units of the listed security, for the per-share purification amount."""
        try:
            listed, ratio, source, found = self._counts(ticker, filing)
            count = max(listed, key=lambda c: c.day)
            self._checked(ticker, count, ratio)
            factor = self._splits_since(ticker, min(count.day, date.fromisoformat(filing.report_date)), count.day)
        except (history.Unknown, UpstreamDataError) as exc:
            notes.append(f"shares_outstanding: no filed count could be used ({exc})")
            return None, ShareClasses([], None, None, None, str(exc))
        notes.extend(found)
        notes.append(f"shares_outstanding is in {ticker.upper()} shares, each standing for {ratio} ordinary "
                     f"share(s): {source}")
        total = count.shares * factor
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
            listed, ratio, source, _ = self._counts(ticker, filing)
            if has_closes_as_traded(self.prices):
                counts = listed
                basis = on_statement_date(self.prices, ticker, day, counts, today, date.fromisoformat(filing.report_date))
            else:
                closes, splits = self.prices.get_price_history(ticker, day - _HISTORY_MARGIN, today)
                counts = history.unambiguous_counts(listed, splits)
                basis = history.on_date(day, closes, counts, splits, self.prices.name)
            self._checked(ticker, history.count_on_or_before(counts, day), ratio)
            basis["shares"]["ordinary_shares_per_listed_share"] = ratio
            basis["shares"]["ratio_source"] = source
            return {"method": method, **basis, "unknown_reason": None}
        except (history.Unknown, UpstreamDataError) as exc:
            return {"method": method, "value": None, "unknown_reason": str(exc)}
