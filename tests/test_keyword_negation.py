import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.screening import PROHIBITED_KEYWORDS, matches_keyword
from test_industry_table import FINANCIALS


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


# Bug 6b231372: "Non-Alcoholic" is not "alcohol".

@pytest.mark.parametrize("text", ["beverages - non-alcoholic", "non alcoholic drinks", "alcohol-free beer"])
def test_negated_alcohol_is_not_a_hit(text):
    assert not matches_keyword(text, PROHIBITED_KEYWORDS)


@pytest.mark.parametrize("text", ["alcoholic beverages", "alcohol", "non-bank lender", "beer and alcohol"])
def test_other_keyword_hits_stand(text):
    assert matches_keyword(text, PROHIBITED_KEYWORDS)


def test_soft_drink_maker_is_not_excluded():
    result = screen({"name": "Non-Alcoholic Drinks Co", "sic_code": "2086"})
    assert result.status == "compliant"
    # Coca-Cola's own code covers brewers too, so it stays unknown, but no word in it excludes.
    result = screen({"name": "Coca-Cola Co", "industry": "Beverages - Non-Alcoholic", "sic_code": "2080"})
    assert result.reason_codes == ["industry_unknown"]
