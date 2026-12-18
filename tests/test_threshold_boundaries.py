from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine

BASE_FINANCIALS = {
    "market_cap": "1000",
    "interest_bearing_debt": "0",
    "interest_bearing_deposits": "0",
    "total_income": "1000",
    "non_permissible_income": "0",
    "total_assets": "1000",
    "tangible_assets": "500",
    "outstanding_shares": "100",
    "as_of": "2025-12-31",
    "balance_sheet_date": "2025-12-31",
}


def screen(**overrides):
    payload = {
        "companies": {
            "TEST": {
                "profile": {"name": "Test Co", "sector": "Technology", "industry": "Software - Infrastructure"},
                "financials": {**BASE_FINANCIALS, **overrides},
            }
        }
    }
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


# Book method divides by total_assets, market-cap method by market_cap; the other
# denominator is set large so only the method under test sits on the boundary.
BOOK = {"total_assets": "1000", "market_cap": "100000", "tangible_assets": "500"}
MARKET = {"market_cap": "1000", "total_assets": "100000", "tangible_assets": "50000"}

MAXIMUM_CASES = [
    # (field, value, reason_code, should_fail)
    ("interest_bearing_debt", "300.04", "debt_ratio_exceeded", True),
    ("interest_bearing_debt", "300.01", "debt_ratio_exceeded", True),
    ("interest_bearing_debt", "300", "debt_ratio_exceeded", False),
    ("interest_bearing_debt", "299.99", "debt_ratio_exceeded", False),
    ("interest_bearing_deposits", "300.04", "deposit_ratio_exceeded", True),
    ("interest_bearing_deposits", "300", "deposit_ratio_exceeded", False),
    ("interest_bearing_deposits", "299.99", "deposit_ratio_exceeded", False),
]


@pytest.mark.parametrize("method_key,denominators", [
    ("aaoifi_book_method", BOOK),
    ("market_cap_method", MARKET),
])
@pytest.mark.parametrize("field,value,code,should_fail", MAXIMUM_CASES)
def test_debt_and_deposit_boundaries(method_key, denominators, field, value, code, should_fail):
    result = screen(**denominators, **{field: value})
    method = result.methodologies[method_key]
    assert method["compliant"] is not should_fail
    assert (code in method["reason_codes"]) is should_fail
    other_key = "market_cap_method" if method_key == "aaoifi_book_method" else "aaoifi_book_method"
    assert result.methodologies[other_key]["compliant"] is True
    if method_key == "aaoifi_book_method":
        assert result.compliant is not should_fail


@pytest.mark.parametrize("value,should_fail", [
    ("50.04", True),
    ("50.01", True),
    ("50", False),
    ("49.99", False),
])
def test_non_permissible_income_boundary(value, should_fail):
    result = screen(non_permissible_income=value)
    assert result.compliant is not should_fail
    for method in result.methodologies.values():
        assert method["compliant"] is not should_fail
        assert ("non_permissible_income_exceeded" in method["reason_codes"]) is should_fail


@pytest.mark.parametrize("value,should_fail", [
    ("333.25", True),
    ("333.29", True),
    ("333.3", False),
    ("333.31", False),
])
def test_tangible_assets_boundary(value, should_fail):
    result = screen(tangible_assets=value)
    assert result.compliant is not should_fail
    for method in result.methodologies.values():
        assert method["compliant"] is not should_fail
        assert ("tangible_assets_below_threshold" in method["reason_codes"]) is should_fail


def test_reported_ratios_stay_rounded():
    result = screen(interest_bearing_debt="300.04", tangible_assets="333.25", non_permissible_income="50.04")
    assert result.status == "non_compliant"
    assert result.ratios["debt_to_total_assets"] == Decimal("0.3000")
    assert str(result.ratios["debt_to_market_cap"]) == "0.3000"
    assert str(result.ratios["tangible_assets_pct"]) == "33.33"
    assert str(result.ratios["non_permissible_income_pct"]) == "5.00"
    book_ratios = result.methodologies["aaoifi_book_method"]["ratios"]
    assert str(book_ratios["debt_to_total_assets"]) == "0.3000"
    assert "debt/market_cap=0.3000" in result.report
