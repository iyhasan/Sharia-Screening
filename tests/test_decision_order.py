import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from tests.test_industry_table import FINANCIALS


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


# Bug 6b23129a: a sector exclusion stands without financials.

@pytest.mark.parametrize("fail", [True, False])
def test_excluded_sector_needs_no_financials(fail):
    provider = local({"name": "X Casinos", "industry": "Resorts & Casinos"}, financials=None)
    result = ScreenEngine(provider).screen("TEST", fail_on_insufficient_data=fail)
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]
    assert result.citations == ["AAOIFI §2/1, §3/4/1"]


def test_financials_are_not_fetched_for_an_excluded_sector():
    provider = local({"industry": "Tobacco"})
    provider.get_financials = lambda ticker: pytest.fail("financials fetched")
    assert ScreenEngine(provider).screen("TEST").reason_codes == ["prohibited_activity"]



def test_insufficient_data_keeps_the_industry_matches():
    result = screen({"industry": "Grocery Stores", "sic_code": "5411"}, {**FINANCIALS, "market_cap": -5})
    assert result.reason_codes == ["invalid_financial_data"]
    assert [m["key"] for m in result.industry_matches] == ["5411", "Grocery Stores"]
    assert result.review_flags == ["industry_needs_revenue_check"]
    assert "Industry table:" in result.report
