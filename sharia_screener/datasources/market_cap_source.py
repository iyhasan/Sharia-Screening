"""The market cap a market_cap_date ruling asks for, from a price source and SEC share counts.

A price source has `close_on` and `closes` (as traded: SecPriceSource) or `get_price_history`
and `name` (restated for splits: a licensed vendor's, given to UnifiedProvider).
"""
from __future__ import annotations

import calendar
from dataclasses import replace
from datetime import date, timedelta

from sharia_screener import market_cap_history as history
from sharia_screener.datasources import new_listing
from sharia_screener.datasources.sec_filing_source import (
    CLASS_AXIS, COVER_SHARES, SecFilingSource, balance_sheet_classes,
)
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.datasources.share_classes import equal_classes, issuer_classes, with_listed_classes
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import Financials

# Prices are read from this far before a window, so the splits after every share count used are seen.
_HISTORY_MARGIN = timedelta(days=history.SHARE_COUNT_MAX_AGE_DAYS + history.PRICE_LOOKBACK_DAYS)


def _add_months(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def has_closes_as_traded(prices) -> bool:
    return hasattr(prices, "close_on")


def on_statement_date(prices, ticker: str, day: date, counts: list, today: date, since: date = None) -> dict:
    """Market cap from the newest as-traded price and a count on its basis. `since`: an earlier date from
    which no split may have happened either, such as that of a depositary-share ratio."""
    price = prices.close_on(ticker, day)
    count = history.count_on_or_before(counts, day)
    start = min(count.day, since or count.day)
    earliest = min(start, price.day) - timedelta(days=history.PRICE_MAX_AGE_DAYS)
    seen = prices.closes(ticker, earliest, min(max(count.filed, day) + timedelta(days=14), today))
    history.check_same_basis(count if since is None else replace(count, day=start),
                             counts, price.day, {**seen, price.day: price.price})
    return history.on_date(day, {price.day: price.price}, counts, [], price.source,
                           history.PRICE_MAX_AGE_DAYS)


class MarketCapSource:
    def __init__(self, sec: SecXbrlSource, filings: SecFilingSource, prices):
        self.sec, self.filings, self.prices = sec, filings, prices

    def market_cap(self, ticker: str, method: str, financials: Financials, today: date) -> dict:
        """{"method", "value", "unknown_reason", ...provenance}; value None when it cannot be computed."""
        try:
            return {"method": method, **self._compute(ticker, method, financials, today), "unknown_reason": None}
        except (history.Unknown, UpstreamDataError) as exc:
            return {"method": method, "value": None, "unknown_reason": str(exc)}

    def _compute(self, ticker: str, method: str, financials: Financials, today: date) -> dict:
        if method == "statement_date":
            day = financials.balance_sheet_date
            if day is None:
                raise history.Unknown("the balance-sheet date is unknown")
            if has_closes_as_traded(self.prices):
                try:
                    return on_statement_date(self.prices, ticker, day, self._counts(ticker, financials, day), today)
                except history.Unknown:
                    listing = new_listing.latest(self.sec, ticker, day)
                    if listing is None:
                        raise
                    return history.on_date(listing.day, {listing.day: listing.price}, [listing.count], [], listing.source)
            closes, splits = self.prices.get_price_history(ticker, day - _HISTORY_MARGIN, today)
            counts = history.unambiguous_counts(self._counts(ticker, financials, day), splits)
            return history.on_date(day, closes, counts, splits, self.prices.name)
        if has_closes_as_traded(self.prices):
            raise history.Unknown(f"market_cap_date={method} needs a closing price for every month or day of the "
                                  "period, and the SEC publishes them only for some days")
        if method == "average_36m_month_end":
            start = history.month_start(today, 36)
            closes, splits = self.prices.get_price_history(ticker, start - _HISTORY_MARGIN, today)
            counts = history.unambiguous_counts(self._counts(ticker, financials, None), splits)
            return history.month_end_average(today, 36, closes, counts, splits, self.prices.name)
        if method == "average_24m_daily":
            start = _add_months(today, -24)
            closes, splits = self.prices.get_price_history(ticker, start - _HISTORY_MARGIN, today)
            counts = history.unambiguous_counts(self._counts(ticker, financials, None), splits)
            return history.daily_average(today, start, closes, counts, splits, self.prices.name)
        raise history.Unknown(f"market_cap_date={method} has no price-history method")

    def _counts(self, ticker: str, financials: Financials, day) -> list:
        detail = financials.share_classes
        if detail is None or detail.normalized is None:
            problem = detail.problem if detail else "no share-class detail"
            raise history.Unknown(f"the company's share classes are not known: {problem}")
        if not detail.classes:
            return history.sec_share_counts(self.sec.get_company_facts(ticker) or {})
        if day is None:
            raise history.Unknown("per-class share counts across the window would need every filing's "
                                  "XBRL instance, which is not read; companyfacts drops per-class counts")
        return [*self._count_a_filing_earlier(ticker, day), self._class_equivalent_count(ticker, day)]

    def _count_a_filing_earlier(self, ticker: str, day: date) -> list:
        """The count of the period before, as first filed: a split since then shows as a jump between the two."""
        filing, _ = self.filings.filing_before(ticker, day)
        if filing is None or not filing.report_date or filing.report_date >= day.isoformat():
            return []
        try:
            return [self._class_equivalent_count(ticker, date.fromisoformat(filing.report_date))]
        except history.Unknown:
            return []

    def _class_equivalent_count(self, ticker: str, day: date) -> history.ShareCount:
        # Classes valued at the screened class's price scaled by economic weight: the other
        # classes may not trade (GOOGL class B), so no price of their own is available.
        filing, filed = self.filings.filing_for_period(ticker, day.isoformat())
        if filing is None:
            raise history.Unknown(f"no SEC 10-K or 10-Q XBRL instance for the period ending {day}")
        issuer = issuer_classes(filing.cik)
        equal = None
        if issuer is None:
            annual = self.filings.latest_annual_filing(ticker)
            issuer = equal = equal_classes(annual, ticker) if annual else None
        if issuer is None or ticker.upper() not in issuer.tickers:
            raise history.Unknown("the class weights are not on file (sharia_screener/data/share_classes.json)")
        filing = with_listed_classes(filing, issuer)
        at_day = replace(filing, facts=tuple(f for f in filing.facts if f.end == day.isoformat()))
        counts, problem = balance_sheet_classes(at_day, issuer.not_classes)
        counts = {m: v for m, v in counts.items() if v}  # a class with no shares out needs no weight
        if equal and (problem or not set(equal.weights) <= set(counts)):
            return self._cover_count_before(ticker, day, equal)
        if problem or not counts:
            raise history.Unknown(f"no per-class balance-sheet share count on {day} in SEC {filing.form} "
                                  f"{filing.accession}" + (f" ({problem})" if problem else ""))
        unweighted = sorted(set(counts) - set(issuer.weights))
        if unweighted:
            raise history.Unknown(f"no economic weight on file for {', '.join(unweighted)} in SEC {filing.form} "
                                  f"{filing.accession} (sharia_screener/data/share_classes.json)")
        screened = issuer.tickers[ticker.upper()]
        shares = history.screened_class_equivalent(list(counts.items()), issuer.weights, screened)
        return history.ShareCount(day, shares, date.fromisoformat(filed),
                                  f"SEC {filing.form} {filing.accession} balance sheet, {len(counts)} classes "
                                  f"in {screened} equivalents by economic weight")

    def _cover_count_before(self, ticker: str, day: date, equal) -> history.ShareCount:
        """The last cover page before the day, as for a company with one class."""
        filing, filed = self.filings.filing_before(ticker, day)
        cover = set() if filing is None else {f for f in filing.facts if f.concept == COVER_SHARES and f.start is None}
        counts = {f.dimensions[0][1]: f.value for f in cover if len(f.dimensions) == 1 and f.dimensions[0][0] == CLASS_AXIS}
        dates = {f.end for f in cover}
        if set(counts) != set(equal.weights) or len(cover) != len(counts) or len(dates) != 1 or max(dates) > day.isoformat():
            raise history.Unknown(f"no share count for every class on or before {day}, on the balance sheet or a cover page")
        return history.ShareCount(date.fromisoformat(dates.pop()), sum(counts.values()), date.fromisoformat(filed),
                                  f"SEC {filing.form} {filing.accession} cover page, {len(counts)} classes with equal rights")
