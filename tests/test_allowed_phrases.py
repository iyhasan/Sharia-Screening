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


def screen(name, sector="", industry=""):
    profile = {"name": name, "sector": sector, "industry": industry}
    payload = {"companies": {"TEST": {"profile": profile, "financials": FINANCIALS}}}
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


@pytest.mark.parametrize(
    "name, industry",
    [
        ("Acme Halal Casino sharia compliant", "Resorts & Casinos"),
        ("Shariah Compliant Brewing Co", "Beverages - Alcohol"),
        ("Islamic Finance Gaming Ltd", "Gambling"),
    ],
)
def test_allowed_phrase_does_not_cancel_other_prohibited_label(name, industry):
    assert screen(name, industry=industry).reason_codes == ["prohibited_activity"]


@pytest.mark.parametrize(
    "name, industry",
    [
        ("Acme Islamic Bank", "Islamic Banking"),
        ("Acme Holdings", "Islamic Banks"),
        ("Acme Islamic Finance", "Islamic Finance"),
    ],
)
def test_allowed_phrase_still_exempts_its_own_words(name, industry):
    # These labels are not in the industry table, so the result is insufficient_data
    # (industry unknown) rather than compliant; the keyword screen must not exclude.
    result = ScreenEngine(provider=LocalJsonProvider({"companies": {"TEST": {
        "profile": {"name": name, "sector": "Financials", "industry": industry},
        "financials": FINANCIALS}}})).screen("TEST", fail_on_insufficient_data=False)
    assert result.reason_codes == ["industry_unknown"]
