"""The market cap of a depositary share: ordinary shares over the filed ratio, checked against Yahoo's count."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from sharia_screener.datasources.cover_page import Listing
from sharia_screener.datasources.foreign_filings import ForeignFilings
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.market_cap_history import Split

DAY, TODAY = date(2026, 3, 31), date(2026, 12, 17)


def foreign(title="American Depositary Shares, each representing eight shares", count=8000, implied=1000,
            balance_sheet=None, splits=(), form="20-F"):
    fact = Fact("dei:EntityCommonStockSharesOutstanding", Decimal(count), "shares", None, str(DAY), ())
    filing = Filing("1", "acc", form, str(DAY), "", (fact,), (Listing("ABC", title, None),))
    entries = [] if balance_sheet is None else [
        {"end": str(DAY), "val": balance_sheet, "filed": "2026-06-20", "form": "20-F", "accn": "acc"}]
    sec = SimpleNamespace(get_company_facts=lambda t: {"facts": {"us-gaap": {
        "CommonStockSharesOutstanding": {"units": {"shares": entries}}}}})
    filings = SimpleNamespace(latest_annual_filing=lambda t: filing, filing_date=lambda t, a: date(2026, 6, 20))
    yf = SimpleNamespace(
        get_market_data=lambda t: {"shares_outstanding": None if implied is None else Decimal(implied)},
        get_price_history=lambda t, start, end: ({DAY: Decimal("50")}, list(splits)))
    return ForeignFilings(sec, filings, yf)


def cap(source, method="statement_date"):
    return source.market_cap("ABC", method, SimpleNamespace(balance_sheet_date=DAY), TODAY)


def test_the_ordinary_count_is_divided_by_the_ratio():
    basis = cap(foreign())
    assert basis["value"] == Decimal("50000")
    assert basis["shares"]["shares"] == 1000 and basis["shares"]["ordinary_shares_per_listed_share"] == 8


def test_a_missing_ratio_leaves_the_market_cap_unknown():
    basis = cap(foreign(title="American Depositary Shares"))
    assert basis["value"] is None and "does not say of how many shares" in basis["unknown_reason"]


@pytest.mark.parametrize("implied", [500, 880, 1150, 8000])
def test_a_count_that_does_not_fit_yahoos_is_refused(implied):
    basis = cap(foreign(implied=implied))
    assert basis["value"] is None and "more than 10% apart" in basis["unknown_reason"]


def test_without_yahoos_count_nothing_checks_the_ratio():
    assert cap(foreign(implied=None))["value"] is None


def test_a_balance_sheet_count_corrects_a_mistyped_cover_count():
    # Alibaba's 20-F for March 2026 leaves the last digit off its cover-page count.
    assert cap(foreign(count=800, balance_sheet=8000))["value"] == Decimal("50000")


def test_a_later_split_of_the_depositary_share_is_applied_once():
    basis = cap(foreign(implied=2000, splits=[Split(date(2026, 9, 1), Decimal("2"))]))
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
