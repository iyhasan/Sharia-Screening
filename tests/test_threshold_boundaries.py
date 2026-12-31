from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.models import CompanyProfile, Financials
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap

BASE_FINANCIALS = {
    "market_cap": "1000",
    "interest_bearing_debt": "0",
    "interest_bearing_deposits": "0",
    "interest_bearing_securities": "0", "finance_leases": "0",
    "total_income": "1000",
    "non_permissible_income": "0",
    "total_assets": "1000",
    "tangible_assets": "500",
    "outstanding_shares": "100",
    "as_of": "2025-12-31",
    "balance_sheet_date": "2025-12-31", "market_cap_date": "2025-12-31",
}


def screen(**overrides):
    payload = {
        "companies": {
            "TEST": {
                "profile": {"name": "Test Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
                "financials": {**BASE_FINANCIALS, **overrides},
            }
        }
    }
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


# Book method divides by total_assets, market-cap method by market_cap; the other
# denominator is set large so only the method under test sits on the boundary.
BOOK = {"total_assets": "1000", "market_cap": "100000", "tangible_assets": "500"}
MARKET = {"market_cap": "1000", "total_assets": "100000", "tangible_assets": "50000"}

# Owner ruling 2026-12-17: a ratio exactly at a limit passes. Comparisons use the
# exact ratio, so a value that rounds to the limit (300.0001 -> 0.3000) still fails.
MAXIMUM_CASES = [
    # (field, value, reason_code, should_fail)
    ("interest_bearing_debt", "300.04", "debt_ratio_exceeded", True),
    ("interest_bearing_debt", "300.01", "debt_ratio_exceeded", True),
    ("interest_bearing_debt", "300.0001", "debt_ratio_exceeded", True),
    ("interest_bearing_debt", "300", "debt_ratio_exceeded", False),
    ("interest_bearing_debt", "299.9999", "debt_ratio_exceeded", False),
    ("interest_bearing_debt", "299.99", "debt_ratio_exceeded", False),
    ("interest_bearing_deposits", "300.04", "deposit_ratio_exceeded", True),
    ("interest_bearing_deposits", "300.01", "deposit_ratio_exceeded", True),
    ("interest_bearing_deposits", "300.0001", "deposit_ratio_exceeded", True),
    ("interest_bearing_deposits", "300", "deposit_ratio_exceeded", False),
    ("interest_bearing_deposits", "299.9999", "deposit_ratio_exceeded", False),
    ("interest_bearing_deposits", "299.99", "deposit_ratio_exceeded", False),
]


@pytest.mark.parametrize("method_key,denominators", [
    ("total_assets_method", BOOK),
    ("market_cap_method", MARKET),
])
@pytest.mark.parametrize("field,value,code,should_fail", MAXIMUM_CASES)
def test_debt_and_deposit_boundaries(method_key, denominators, field, value, code, should_fail):
    result = screen(**denominators, **{field: value})
    method = result.methodologies[method_key]
    assert method["compliant"] is not should_fail
    assert (code in method["reason_codes"]) is should_fail
    other_key = "market_cap_method" if method_key == "total_assets_method" else "total_assets_method"
    assert result.methodologies[other_key]["compliant"] is True
    # Both methods must pass, so the method on its limit decides the headline either way.
    assert result.compliant is not should_fail
    assert result.status == ("non_compliant" if should_fail else "compliant")


@pytest.mark.parametrize("value,should_fail", [
    ("50.04", True),
    ("50.01", True),
    ("50.0001", True),
    ("50", False),
    ("49.9999", False),
    ("49.99", False),
])
def test_non_permissible_income_boundary(value, should_fail):
    result = screen(non_permissible_income=value)
    assert result.compliant is not should_fail
    for method in result.methodologies.values():
        assert method["compliant"] is not should_fail
        assert ("non_permissible_income_exceeded" in method["reason_codes"]) is should_fail


# A minimum: meeting it (30% of total assets, SS 21 cl. 3/19) passes.
@pytest.mark.parametrize("value,should_fail", [
    ("299.95", True),
    ("299.99", True),
    ("299.9999", True),
    ("300", False),
    ("300.0001", False),
    ("300.01", False),
])
def test_tangible_assets_boundary(value, should_fail):
    result = screen(tangible_assets=value)
    assert result.compliant is not should_fail
    for method in result.methodologies.values():
        assert method["compliant"] is not should_fail
        assert ("tangible_assets_below_threshold" in method["reason_codes"]) is should_fail


def test_reported_ratios_stay_rounded():
    result = screen(interest_bearing_debt="300.04", tangible_assets="299.96", non_permissible_income="50.04")
    assert result.status == "non_compliant"
    assert result.ratios["debt_to_total_assets"] == Decimal("0.3000")
    assert str(result.ratios["debt_to_market_cap"]) == "0.3000"
    assert str(result.ratios["tangible_assets_pct"]) == "30.00"
    assert str(result.ratios["non_permissible_income_pct"]) == "5.00"
    book_ratios = result.methodologies["total_assets_method"]["ratios"]
    assert str(book_ratios["debt_to_total_assets"]) == "0.3000"
    assert "debt/market_cap=0.3000" in result.report


def test_every_ratio_at_its_limit_at_once_is_compliant():
    result = screen(market_cap="1000", total_assets="1000", interest_bearing_debt="300",
                    interest_bearing_deposits="300", non_permissible_income="50", tangible_assets="300")

    assert (result.status, result.reason_codes) == ("compliant", [])
    for method in result.methodologies.values():
        assert {s["status"] for s in method["screens"].values()} == {"pass"}


@pytest.mark.parametrize("value,should_fail", [("0.25", False), ("0.2500001", True)])
def test_a_custom_threshold_also_passes_at_the_limit(value, should_fail):
    payload = {"companies": {"TEST": {
        "profile": {"name": "Test Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
        "financials": {**BASE_FINANCIALS, "interest_bearing_debt": str(Decimal(value) * 1000)},
    }}}
    engine = ScreenEngine(LocalJsonProvider(payload), thresholds={"debt_to_market_cap": Decimal("0.25")})
    assert engine.screen("TEST").compliant is not should_fail


@pytest.mark.parametrize("floor,status,screen_status", [
    # The known part of an unknown non-permissible income fails only when over the limit.
    ("50", "insufficient_data", "unknown"),
    ("50.0001", "non_compliant", "fail"),
])
def test_known_part_of_non_permissible_income_at_the_limit(floor, status, screen_status):
    class Stub(StatementDatedCap, DataProvider):
        def get_company_profile(self, ticker):
            return CompanyProfile(ticker=ticker, name="Test Co", sector="Technology", industry="Services-Prepackaged Software")

        def get_financials(self, ticker):
            figures = {k: Decimal(v) for k, v in BASE_FINANCIALS.items() if k in Financials.__dataclass_fields__ and "date" not in k and k != "as_of"}
            return Financials(**{**figures, "non_permissible_income": None}, as_of="2025-12-31",
                              balance_sheet_date=date(2025, 12, 31), non_permissible_income_floor=Decimal(floor),
                              deposit_components={"interest_bearing_securities": Decimal("0")}, debt_components={"finance_leases": Decimal("0")})

    result = ScreenEngine(Stub()).screen("TEST", fail_on_insufficient_data=False)
    assert result.status == status
    for method in result.methodologies.values():
        assert method["screens"]["non_permissible_income"]["status"] == screen_status
