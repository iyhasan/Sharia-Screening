from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine, screen_many, screen_ticker
from sharia_screener.exceptions import ConfigurationError, UpstreamDataError, ValidationError
from sharia_screener.providers.base import DataProvider

FINANCIALS = {
    "market_cap": 1000,
    "interest_bearing_debt": 100,
    "interest_bearing_deposits": 100,
    "total_income": 1000,
    "non_permissible_income": 10,
    "total_assets": 1000,
    "tangible_assets": 500,
    "outstanding_shares": 100,
    "as_of": "2025-12-31",
}
PROFILE = {"name": "Clean Co", "sector": "Technology", "industry": "Software"}


def company(**financial_overrides):
    financials = {k: v for k, v in {**FINANCIALS, **financial_overrides}.items() if v is not None}
    return {"profile": PROFILE, "financials": financials}


PAYLOAD = {
    "companies": {
        "CLEAN": company(),
        "NOINCOME": company(non_permissible_income=None),
        "NOFIN": {"profile": PROFILE},
    }
}


class FailingSource(DataProvider):
    """Stands in for a data source that is down or refuses the request."""

    def __init__(self, error):
        self.error = error

    def get_company_profile(self, ticker):
        raise self.error

    def get_financials(self, ticker):
        raise self.error


def test_missing_input_is_insufficient_data_naming_the_input():
    result = screen_ticker("NOINCOME", LocalJsonProvider(PAYLOAD), fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert result.compliant is False
    assert result.reason_codes == ["missing_required_data"]
    assert result.missing_inputs == ["non_permissible_income"]
    assert all(value is None for value in result.ratios.values())
    assert result.wash_percentage is None and result.methodologies == {}
    assert "Missing: non_permissible_income." in result.report
