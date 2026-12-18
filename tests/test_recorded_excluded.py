"""Sector-excluded tickers screened end to end on recorded SEC and Yahoo payloads (see tests/fixtures/README.md)."""
import pytest

from recorded import patch_network
from sharia_screener import ScreenEngine, UnifiedProvider

SEC = "SEC submissions (sic, sicDescription)"
YAHOO = "Yahoo Finance (industry)"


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


def test_tap_brewer_is_excluded_by_both_sources(unified):
    result = ScreenEngine(unified).screen("TAP")
    assert (result.status, result.compliant, result.reason_codes) == ("non_compliant", False, ["prohibited_activity"])
    assert matches(result) == [
        ("sic", "2082", "prohibited", SEC),
        ("yahoo_industry", "Beverages - Brewers", "prohibited", YAHOO),
    ]
    assert result.citations == ["AAOIFI §2/1, §3/4/1"]
    assert result.screens == {} and result.wash_percentage is None


def test_lvs_casino_is_excluded_by_yahoo_beside_a_mixed_sic(unified):
    # SEC files Las Vegas Sands under SIC 7011 Hotels & Motels; only Yahoo names the casinos.
    result = ScreenEngine(unified).screen("LVS")
    assert (result.status, result.reason_codes) == ("non_compliant", ["prohibited_activity"])
    assert matches(result) == [
        ("sic", "7011", "mixed", SEC),
        ("yahoo_industry", "Resorts & Casinos", "prohibited", YAHOO),
    ]
    assert result.review_flags == ["industry_needs_revenue_check"]
    assert "Resorts & Casinos -> prohibited (§2/1) [proposed] from Yahoo Finance (industry)" in result.report


def test_tap_is_excluded_on_its_sec_sic_code_when_yahoo_gives_nothing(unified, monkeypatch):
    monkeypatch.setattr(unified.yf, "get_profile", lambda ticker: {})
    result = ScreenEngine(unified).screen("TAP")
    assert result.reason_codes == ["prohibited_activity"]
    assert matches(result) == [("sic", "2082", "prohibited", SEC)]


def test_lvs_without_yahoo_is_never_compliant(unified, monkeypatch):
    # SIC 7011 alone cannot tell a hotel from a casino resort, so the industry is unknown.
    monkeypatch.setattr(unified.yf, "get_profile", lambda ticker: {})
    result = ScreenEngine(unified).screen("LVS", fail_on_insufficient_data=False)
    assert (result.status, result.reason_codes) == ("insufficient_data", ["industry_unknown"])
    assert result.missing_inputs == ["industry"]
