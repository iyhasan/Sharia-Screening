import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.exceptions import ValidationError

BASE_FINANCIALS = {
    "market_cap": "1000",
    "interest_bearing_debt": "100",
    "interest_bearing_deposits": "100", "interest_bearing_securities": 0, "finance_leases": 0,
    "total_income": "1000",
    "non_permissible_income": "10",
    "total_assets": "1000",
    "tangible_assets": "500",
    "outstanding_shares": "100",
    "as_of": "2025-12-31",
    "balance_sheet_date": "2025-12-31", "market_cap_date": "2025-12-31",
}

INVALID_CASES = {
    "negative_market_cap": {"market_cap": "-1000"},
    "negative_debt": {"interest_bearing_debt": "-100"},
    "negative_deposits": {"interest_bearing_deposits": "-100"},
    "negative_total_income": {"total_income": "-1000", "non_permissible_income": "-900"},
    "negative_total_income_positive_npi": {"total_income": "-1000", "non_permissible_income": "900"},
    "negative_non_permissible_income": {"non_permissible_income": "-10"},
    "negative_total_assets": {"total_assets": "-1000", "tangible_assets": "-500"},
    "negative_tangible_assets": {"tangible_assets": "-500"},
    "negative_outstanding_shares": {"outstanding_shares": "-100"},
    "zero_market_cap": {"market_cap": "0"},
    "zero_total_assets": {"total_assets": "0", "tangible_assets": "0"},
    "zero_total_income": {"total_income": "0", "non_permissible_income": "0"},
    "zero_outstanding_shares": {"outstanding_shares": "0"},
    "tangible_exceeds_total_assets": {"tangible_assets": "1000.01"},
    "npi_exceeds_total_income": {"non_permissible_income": "1000.01"},
    "nan_debt": {"interest_bearing_debt": "NaN"},
}


def engine_for(overrides):
    payload = {
        "companies": {
            "TEST": {
                "profile": {"name": "Test Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
                "financials": {**BASE_FINANCIALS, **overrides},
            }
        }
    }
    return ScreenEngine(provider=LocalJsonProvider(payload))


def test_base_financials_are_valid():
    assert engine_for({}).screen("TEST").status == "compliant"


@pytest.mark.parametrize("overrides", INVALID_CASES.values(), ids=INVALID_CASES.keys())
def test_invalid_financials_raise(overrides):
    with pytest.raises(ValidationError, match="Invalid financial data"):
        engine_for(overrides).screen("TEST")


@pytest.mark.parametrize("overrides", INVALID_CASES.values(), ids=INVALID_CASES.keys())
def test_invalid_financials_are_insufficient_data(overrides):
    result = engine_for(overrides).screen("TEST", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert result.compliant is False
    assert result.reason_codes == ["invalid_financial_data"]
    assert result.wash_percentage is None
    assert all(value is None for value in result.ratios.values())


def test_tangible_equal_to_total_assets_is_valid():
    result = engine_for({"tangible_assets": "1000"}).screen("TEST")
    assert result.status == "compliant"
