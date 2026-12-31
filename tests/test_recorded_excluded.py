"""Sector-excluded tickers screened end to end on recorded SEC payloads (see tests/fixtures/README.md)."""
import pytest

from recorded import patch_network
from sharia_screener import ScreenEngine, UnifiedProvider

SEC = "SEC submissions (sic, sicDescription)"


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    provider = UnifiedProvider(sec_user_agent="sharia-screener tests")

    # The sector screen must decide on the profile alone, before any financials are read.
    def no_financials(ticker):
        raise AssertionError(f"financials of {ticker} were fetched")

    monkeypatch.setattr(provider, "get_financials", no_financials)
    return provider


def matches(result):
    return [(m["source"], m["key"], m["classification"], m["from"]) for m in result.industry_matches]


def test_tap_brewer_is_excluded_on_its_sec_sic_code(unified):
    result = ScreenEngine(unified).screen("TAP")
    assert (result.status, result.compliant, result.reason_codes) == ("non_compliant", False, ["prohibited_activity"])
    assert matches(result) == [("sic", "2082", "prohibited", SEC)]
    assert result.citations == ["AAOIFI §2/1, §3/4/1"]
    assert result.screens == {} and result.wash_percentage is None
