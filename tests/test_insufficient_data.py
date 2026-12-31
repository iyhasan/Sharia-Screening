from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine, screen_many, screen_ticker
from sharia_screener.exceptions import ConfigurationError, UpstreamDataError, ValidationError
from sharia_screener.providers.base import DataProvider

FINANCIALS = {
    "market_cap": 1000,
    "interest_bearing_debt": 100,
    "interest_bearing_deposits": 100, "interest_bearing_securities": 0, "finance_leases": 0,
    "total_income": 1000,
    "non_permissible_income": 10,
    "total_assets": 1000,
    "tangible_assets": 500,
    "outstanding_shares": 100,
    "as_of": "2025-12-31",
    "balance_sheet_date": "2025-12-31", "market_cap_date": "2025-12-31",
}
PROFILE = {"name": "Clean Co", "sector": "Technology", "industry": "Services-Prepackaged Software"}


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


@pytest.mark.parametrize(
    "ticker, reason",
    [("UNKNOWN", "data_source_error"), ("NOFIN", "invalid_source_data")],
)
def test_source_failure_is_insufficient_data_with_its_reason(ticker, reason):
    result = screen_ticker(ticker, LocalJsonProvider(PAYLOAD), fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert result.compliant is False
    assert result.reason_codes == [reason]
    assert result.missing_inputs == []
    assert ticker in result.report


def test_upstream_outage_is_insufficient_data():
    provider = FailingSource(UpstreamDataError("SEC request failed: https://example.invalid"))

    result = screen_ticker("AAPL", provider, fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert result.reason_codes == ["data_source_error"]
    assert "SEC request failed" in result.report


@pytest.mark.parametrize(
    "ticker, error", [("NOINCOME", ValidationError), ("UNKNOWN", UpstreamDataError), ("NOFIN", ValidationError)]
)
def test_failing_ticker_still_raises_when_asked_to(ticker, error):
    with pytest.raises(error):
        screen_ticker(ticker, LocalJsonProvider(PAYLOAD), fail_on_insufficient_data=True)


def test_configuration_error_is_not_turned_into_a_result():
    provider = FailingSource(ConfigurationError("SEC User-Agent is required"))

    with pytest.raises(ConfigurationError):
        ScreenEngine(provider).screen("AAPL", fail_on_insufficient_data=False)


def test_batch_screens_every_ticker_past_a_failure():
    results = screen_many(
        ["UNKNOWN", "NOINCOME", "CLEAN", "NOFIN"],
        LocalJsonProvider(PAYLOAD),
        holdings={"CLEAN": Decimal("3")},
        fail_on_insufficient_data=False,
    )

    assert [(r.ticker, r.status) for r in results] == [
        ("UNKNOWN", "insufficient_data"),
        ("NOINCOME", "insufficient_data"),
        ("CLEAN", "compliant"),
        ("NOFIN", "insufficient_data"),
    ]
    assert results[2].investor_wash_amount == Decimal("0.3000")


def test_batch_still_raises_on_first_failure_when_asked_to():
    with pytest.raises(UpstreamDataError):
        screen_many(["CLEAN", "UNKNOWN"], LocalJsonProvider(PAYLOAD), fail_on_insufficient_data=True)
