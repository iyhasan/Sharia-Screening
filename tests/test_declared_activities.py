import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine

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


def screen(activities, name="Acme Corp", industry="Bottled & Canned Soft Drinks & Carbonated Waters"):
    profile = {"name": name, "sector": "Consumer", "industry": industry,
               "prohibited_activities": activities}
    payload = {"companies": {"TEST": {"profile": profile, "financials": FINANCIALS}}}
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


@pytest.mark.parametrize(
    "activities",
    [["alcohol production"], ["breweries"], ["Gambling operations", "pork processing"]],
)
def test_declared_activity_excludes_without_keyword_match(activities):
    result = screen(activities)
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]
    assert activities[0] in result.report


def test_declared_activity_is_not_lifted_by_allowed_phrase():
    result = screen(["riba", "conventional banking"], name="Acme Islamic Bank")
    assert result.reason_codes == ["prohibited_activity"]


@pytest.mark.parametrize("activities", [[], [""], ["  "]])
def test_no_declared_activity_leaves_screen_to_ratios(activities):
    assert screen(activities).status == "compliant"
