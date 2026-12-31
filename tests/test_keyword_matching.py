from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.providers.unified_provider import UnifiedProvider

FINANCIALS = {
    "market_cap": 1000000,
    "interest_bearing_debt": 0,
    "interest_bearing_deposits": 0, "interest_bearing_securities": 0, "finance_leases": 0,
    "total_income": 100000,
    "non_permissible_income": 0,
    "total_assets": 500000,
    "tangible_assets": 400000,
    "outstanding_shares": 1000,
    "as_of": "2025-12-31",
    "balance_sheet_date": "2025-12-31", "market_cap_date": "2025-12-31",
}


def screen_profile(name, sector="", industry=""):
    payload = {
        "companies": {
            "TEST": {
                "profile": {"name": name, "sector": sector, "industry": industry},
                "financials": FINANCIALS,
            }
        }
    }
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


@pytest.mark.parametrize(
    "name, industry",
    [
        ("Graham Holdings", "Services-Educational Services"),
        ("GRAHAM HOLDINGS", "Services-Educational Services"),
        ("Hamilton Beach Brands", "Electric Housewares & Fans"),
        ("Cal-Maine Foods", "Agricultural Production-Crops"),
    ],
)
def test_keyword_inside_unrelated_word_is_not_excluded(name, industry):
    result = screen_profile(name, industry=industry)
    assert "prohibited_activity" not in result.reason_codes


@pytest.mark.parametrize(
    "name, industry",
    [
        ("Example Resorts", "Hotels & Casinos"),
        ("Example Bancorp", "Regional Banks"),
        ("Example Bancorp", "Commercial Banking"),
        ("Example Ales", "Brewery"),
        ("EXAMPLE LENDERS", "INTEREST-BASED LENDING"),
    ],
)
def test_prohibited_keyword_still_excluded(name, industry):
    result = screen_profile(name, industry=industry)
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]


def test_segment_estimate_ignores_keyword_inside_unrelated_word():
    provider = UnifiedProvider(sec_user_agent="test")
    segments = [
        {"name": "Egg Farms", "revenue": 100},
        {"name": "Graham Crackers", "revenue": 10},
        {"name": "Casinos", "revenue": 50},
    ]
    assert provider._estimate_non_permissible_from_segments(segments) == Decimal("50")
