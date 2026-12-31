"""Owner ruling 2026-12-17 (rule: Data reference period): statements at most 18 months old."""
from datetime import date

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.exceptions import UpstreamDataError, ValidationError
from sharia_screener.screening import MAX_STATEMENT_AGE_MONTHS, _add_months

TODAY = date(2026, 12, 17)  # tests/conftest.py fixes the clock here

FINANCIALS = {
    "market_cap": "1000",
    "interest_bearing_debt": "100",
    "interest_bearing_deposits": "100", "interest_bearing_securities": 0, "finance_leases": 0,
    "total_income": "1000",
    "non_permissible_income": "10",
    "total_assets": "1000",
    "tangible_assets": "500",
    "outstanding_shares": "100",
    "as_of": "statements",
}


def provider(**overrides):
    financials = {**FINANCIALS, "market_cap_date": overrides.get("balance_sheet_date"), **overrides}
    financials = {k: v for k, v in financials.items() if v is not None}
    return LocalJsonProvider({"companies": {"T": {
        "profile": {"name": "Clean Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
        "financials": financials,
    }}})


def screen(engine_kwargs=None, **overrides):
    engine = ScreenEngine(provider(**overrides), **(engine_kwargs or {}))
    return engine.screen("T", fail_on_insufficient_data=False)


def test_the_limit_is_eighteen_months():
    assert MAX_STATEMENT_AGE_MONTHS == 18


@pytest.mark.parametrize("balance_sheet_date, status, age", [
    ("2026-09-30", "compliant", 2),
    ("2025-06-18", "compliant", 17),
    ("2025-06-17", "compliant", 18),  # exactly 18 months: at the limit passes
    ("2025-06-16", "insufficient_data", 18),
    ("2024-12-31", "insufficient_data", 23),
    ("1999-12-31", "insufficient_data", 323),
])
def test_statements_older_than_eighteen_months_are_stale(balance_sheet_date, status, age):
    result = screen(balance_sheet_date=balance_sheet_date)

    assert result.status == status
    assert result.data_period["age_months"] == age
    assert result.data_period["screened_on"] == TODAY
    assert f"{age} months old" in result.report
    if status == "insufficient_data":
        assert result.reason_codes == ["stale_financials"]
        # No source sets a maximum age (docs/RULINGS.md §9): the limit is the owner's own ruling.
        assert result.citations == ["Owner ruling 2026-12-17 (docs/OWNER-DECISIONS.md) Statement age"]
        assert "over the 18-month limit" in result.report
        assert result.purification["status"] == "unknown"
        assert result.methodologies == {}


def test_a_stale_statement_is_insufficient_data_even_when_a_ratio_fails():
    result = screen(balance_sheet_date="2020-12-31", interest_bearing_debt="900")
    assert (result.status, result.reason_codes) == ("insufficient_data", ["stale_financials"])


def test_an_older_income_period_decides_the_age():
    result = screen(balance_sheet_date="2026-09-30", income_period_end="2025-06-16")

    assert result.reason_codes == ["stale_financials"]
    assert "balance sheet 2026-09-30, income period ended 2025-06-16" in result.report


def test_undeclared_statement_date_is_an_unknown_input_never_a_pass():
    result = screen()

    assert (result.status, result.compliant) == ("insufficient_data", False)
    assert result.reason_codes == ["statement_date_unknown"]
    assert result.missing_inputs == ["statement_date"]
    assert result.unknown_inputs[0]["affects"] == [
        "debt", "deposits", "non_permissible_income", "tangible_assets", "purification",
    ]
    assert "age unknown" in result.report


def test_undeclared_statement_date_raises_by_default():
    with pytest.raises(UpstreamDataError) as excinfo:
        ScreenEngine(provider()).screen("T")
    assert excinfo.value.missing_inputs == ["statement_date"]


def test_stale_statement_raises_by_default():
    with pytest.raises(UpstreamDataError, match="23 months old, over the 18-month limit"):
        ScreenEngine(provider(balance_sheet_date="2024-12-31")).screen("T")


def test_a_malformed_date_is_invalid_source_data():
    result = screen(balance_sheet_date="30/09/2026")
    assert result.reason_codes == ["invalid_source_data"]


@pytest.mark.parametrize("dates", [
    {"balance_sheet_date": "2027-01-31"},
    {"balance_sheet_date": "2026-09-30", "income_period_end": "2027-01-31"},
])
def test_a_statement_dated_after_the_screening_date_is_invalid(dates):
    result = screen(**dates)
    assert result.reason_codes == ["invalid_financial_data"]
    with pytest.raises(ValidationError):
        ScreenEngine(provider(balance_sheet_date="2027-01-31")).screen("T")


def test_screening_date_is_injectable():
    later = screen({"today": date(2028, 1, 1)}, balance_sheet_date="2026-09-30")
    assert (later.status, later.data_period["age_months"]) == ("compliant", 15)
    assert later.data_period["screened_on"] == date(2028, 1, 1)
    assert screen({"today": date(2028, 4, 1)}, balance_sheet_date="2026-09-30").reason_codes == ["stale_financials"]


@pytest.mark.parametrize("start, months, end", [
    (date(2025, 6, 17), 18, date(2026, 12, 17)),
    (date(2024, 8, 31), 18, date(2026, 2, 28)),
    (date(2023, 8, 31), 18, date(2025, 2, 28)),
    (date(2022, 8, 31), 18, date(2024, 2, 29)),
])
def test_month_arithmetic_clamps_to_month_end(start, months, end):
    assert _add_months(start, months) == end
