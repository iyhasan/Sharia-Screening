"""The market cap of a depositary share: ordinary shares over the filed ratio, checked against the average behind earnings per share."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from sharia_screener.datasources.cover_page import Listing
from sharia_screener.datasources.foreign_filings import ForeignFilings
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.datasources.sec_prices import Close
from sharia_screener.market_cap_history import Split

DAY, TODAY = date(2026, 3, 31), date(2026, 12, 17)


def foreign(title="American Depositary Shares, each representing eight shares", count=8000, average=8000,
            balance_sheet=None, splits=(), form="20-F", prices=None):
    fact = Fact("dei:EntityCommonStockSharesOutstanding", Decimal(count), "shares", None, str(DAY), ())
    filing = Filing("1", "acc", form, str(DAY), "", (fact,), (Listing("ABC", title, None),))
    entries = [] if balance_sheet is None else [
        {"end": str(DAY), "val": balance_sheet, "filed": "2026-06-20", "form": "20-F", "accn": "acc"}]
    sec = SimpleNamespace(get_company_facts=lambda t: {"facts": {"us-gaap": {
        "CommonStockSharesOutstanding": {"units": {"shares": entries}},
        "WeightedAverageNumberOfSharesOutstandingBasic": {"units": {"shares": [] if average is None else [
            {"start": "2025-04-01", "end": str(DAY), "val": average, "filed": "2026-06-20"}]}}}}})
    filings = SimpleNamespace(latest_annual_filing=lambda t: filing, filing_date=lambda t, a: date(2026, 6, 20))
    prices = prices or SimpleNamespace(
        name="test history", get_price_history=lambda t, start, end: ({DAY: Decimal("50")}, list(splits)))
    return ForeignFilings(sec, filings, prices, None)


def cap(source, method="statement_date"):
    return source.market_cap("ABC", method, SimpleNamespace(balance_sheet_date=DAY), TODAY)


def test_the_ordinary_count_is_divided_by_the_ratio():
    basis = cap(foreign())
    assert basis["value"] == Decimal("50000")
    assert basis["shares"]["shares"] == 1000 and basis["shares"]["ordinary_shares_per_listed_share"] == 8


def test_a_missing_ratio_leaves_the_market_cap_unknown():
    basis = cap(foreign(title="American Depositary Shares"))
    assert basis["value"] is None and "does not say of how many shares" in basis["unknown_reason"]


@pytest.mark.parametrize("average", [4000, 7000, 9000, 64000])
def test_a_count_that_does_not_fit_the_average_is_refused(average):
    basis = cap(foreign(average=average))
    assert basis["value"] is None and "more than 10% apart" in basis["unknown_reason"]


def test_without_an_average_nothing_checks_the_count():
    assert cap(foreign(average=None))["value"] is None


def test_a_balance_sheet_count_corrects_a_mistyped_cover_count():
    # Alibaba's 20-F for March 2026 leaves the last digit off its cover-page count.
    assert cap(foreign(count=800, balance_sheet=8000))["value"] == Decimal("50000")


def test_a_later_split_of_the_depositary_share_is_applied_once():
    basis = cap(foreign(splits=[Split(date(2026, 9, 1), Decimal("2"))]))
    assert basis["value"] == Decimal("100000")


def test_the_averaging_methods_are_not_computed_for_a_foreign_filer():
    assert cap(foreign(), "average_24m_daily")["value"] is None


def test_a_10k_filer_is_left_to_the_us_method():
    assert cap(foreign(form="10-K")) is None


def test_the_purification_count_is_in_listed_shares():
    notes = []
    total, classes = foreign().share_counts("ABC", foreign().annual("ABC"), notes)
    assert (total, classes.normalized) == (Decimal("1000"), Decimal("1000"))
    assert any("each standing for 8 ordinary" in n for n in notes)


def as_traded(later_close):
    return SimpleNamespace(close_on=lambda t, day: Close(day, Decimal("50"), "SEC"),
                           closes=lambda t, start, end: {date(2026, 4, 2): Decimal("51"), date(2026, 9, 1): Decimal(later_close)})


def test_sec_prices_give_the_market_cap_when_nothing_looks_like_a_split():
    basis = cap(foreign(prices=as_traded("55")))
    assert basis["value"] == Decimal("50000") and basis["price"]["source"] == "SEC"


def test_a_split_like_move_leaves_todays_listed_count_unknown():
    # AstraZeneca's receipts of half a share became whole shares: the filed ratio no longer holds.
    notes = []
    source = foreign(prices=as_traded("100"))
    assert source.share_counts("ABC", source.annual("ABC"), notes)[0] is None
    assert "change of the depositary ratio" in notes[0]
