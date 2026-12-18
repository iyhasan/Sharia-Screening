from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import Financials, ScreenEngine, UnifiedProvider
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

# Values as served by data.sec.gov/submissions on 2026-12-14 (trimmed).
SEC_SUBMISSIONS = {
    "0001300514": {"name": "LAS VEGAS SANDS CORP", "sic": "7011", "sicDescription": "Hotels & Motels"},
    "0000019617": {"name": "JPMORGAN CHASE & CO", "sic": "6021", "sicDescription": "National Commercial Banks"},
}
TICKER_MAP = {
    "0": {"cik_str": 1300514, "ticker": "LVS", "title": "LAS VEGAS SANDS CORP"},
    "1": {"cik_str": 19617, "ticker": "JPM", "title": "JPMORGAN CHASE & CO"},
}


def fake_sec_fetch(url):
    if url == SecXbrlSource.TICKER_MAP_URL:
        return TICKER_MAP
    for cik, payload in SEC_SUBMISSIONS.items():
        if url == SecXbrlSource.SUBMISSIONS_URL.format(cik=cik):
            return payload
    raise AssertionError(f"unexpected SEC request: {url}")


class FakeYahoo:
    def __init__(self, profiles):
        self.profiles = profiles

    def get_profile(self, ticker):
        return self.profiles.get(ticker, {"name": "", "sector": "", "industry": "", "business_summary": ""})


CLEAN_FINANCIALS = Financials(
    market_cap=Decimal("1000"),
    interest_bearing_debt=Decimal("100"),
    interest_bearing_deposits=Decimal("100"),
    total_income=Decimal("1000"),
    non_permissible_income=Decimal("10"),
    total_assets=Decimal("1000"),
    tangible_assets=Decimal("500"),
    outstanding_shares=Decimal("100"),
    as_of="2025-12-31", balance_sheet_date=date(2025, 12, 31),
)


@pytest.fixture
def provider(monkeypatch):
    def build(yahoo_profiles):
        unified = UnifiedProvider(sec_user_agent="sharia-screener-tests")
        monkeypatch.setattr(unified.sec, "_fetch_json", fake_sec_fetch)
        unified.yf = FakeYahoo(yahoo_profiles)
        # Ratios here would pass every threshold, so only the sector screen can fail the stock.
        monkeypatch.setattr(unified, "get_financials", lambda ticker: CLEAN_FINANCIALS)
        return unified

    return build


def test_sec_profile_uses_sic_description_from_submissions(monkeypatch):
    sec = SecXbrlSource(user_agent="sharia-screener-tests")
    monkeypatch.setattr(sec, "_fetch_json", fake_sec_fetch)

    assert sec.get_profile("JPM") == {
        "name": "JPMORGAN CHASE & CO",
        "industry": "National Commercial Banks",
        "sector": "",
        "sic": "6021",
        "cik": "19617",
    }


def test_bank_is_excluded_by_its_sec_sic_code(provider):
    result = ScreenEngine(provider({})).screen("JPM")

    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]


def test_casino_is_excluded_by_its_yahoo_industry(provider):
    yahoo = {"LVS": {"name": "Las Vegas Sands Corp.", "sector": "Consumer Cyclical", "industry": "Resorts & Casinos"}}
    unified = provider(yahoo)

    assert unified.get_company_profile("LVS").industry == "Hotels & Motels; Resorts & Casinos"
    result = ScreenEngine(unified).screen("LVS")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]


def test_profile_without_any_classification_is_refused(provider):
    unified = provider({"NOSIC": {"name": "No Sic Corp", "sector": "", "industry": ""}})

    with pytest.raises(UpstreamDataError, match="prohibited activity screen cannot be applied"):
        unified.get_company_profile("NOSIC")
