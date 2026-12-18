import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.screening import PROHIBITED_KEYWORDS, matches_keyword

FINANCIALS = {
    "market_cap": 1000000,
    "interest_bearing_debt": 0,
    "interest_bearing_deposits": 0,
    "total_income": 100000,
    "non_permissible_income": 0,
    "total_assets": 500000,
    "tangible_assets": 400000,
    "outstanding_shares": 1000,
    "as_of": "2025-12-31",
}


def screen(industry="", sic_code="", name="Acme Holdings", ticker="TEST", cik=""):
    profile = {"name": name, "sector": "", "industry": industry, "sic_code": sic_code, "cik": cik}
    payload = {"companies": {ticker: {"profile": profile, "financials": FINANCIALS}}}
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen(ticker, fail_on_insufficient_data=False)


# Owner ruling 2026-12-17: alcohol producers are excluded. Each label must be caught by
# the keywords on their own as well as by the table, so neither is a single point of failure.
@pytest.mark.parametrize(
    "label",
    [
        "Malt Beverages",
        "MALT BEVERAGES",
        "Beverages - Brewers",
        "Beverages - Wineries & Distilleries",
        "Wines, Brandy & Brandy Spirits",
        "Distilled & Blended Liquors",
        "Brewers",
        "Breweries",
        "Wineries",
        "Distilleries",
        "Distillers",
    ],
)
def test_alcohol_labels_hit_the_keywords(label):
    assert matches_keyword(label, PROHIBITED_KEYWORDS)


@pytest.mark.parametrize(
    "industry, sic_code",
    [
        ("Malt Beverages", "2082"),
        ("", "2082"),
        ("", "2084"),
        ("", "2085"),
        ("Beverages; Beverages - Brewers", "2080"),  # Constellation Brands
        ("Beverages; Beverages - Wineries & Distilleries", "2080"),  # Diageo, Brown-Forman
    ],
)
def test_alcohol_producers_are_excluded_by_the_table(industry, sic_code):
    result = screen(industry, sic_code)
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]
    assert any(m["classification"] == "prohibited" for m in result.industry_matches)


def test_beverages_code_alone_is_not_a_pass():
    assert screen("Beverages", "2080").status == "insufficient_data"


def test_soft_drinks_still_pass():
    result = screen("Beverages; Beverages - Non-Alcoholic", "2080", name="Coca Cola Co")
    assert result.status == "compliant"
    assert not matches_keyword("Beverages - Non-Alcoholic", PROHIBITED_KEYWORDS)


@pytest.mark.parametrize("text", ["Winnebago Industries", "Twine Holdings", "Beerline Capital"])
def test_alcohol_words_stay_whole_words(text):
    assert not matches_keyword(text, PROHIBITED_KEYWORDS)


# Owner ruling 2026-12-17: interest-based lenders are excluded.
@pytest.mark.parametrize(
    "industry, sic_code",
    [
        ("Credit Services", ""),
        ("Mortgage Finance", ""),
        ("Savings Institution, Federally Chartered", "6035"),
        ("Savings Institutions, Not Federally Chartered", "6036"),
        ("Personal Credit Institutions", "6141"),
        ("Short-Term Business Credit Institutions", "6153"),
        ("Miscellaneous Business Credit Institution", "6159"),
        ("Mortgage Bankers & Loan Correspondents", "6162"),
        ("Finance Services; Credit Services", "6199"),  # SoFi, Synchrony
    ],
)
def test_lenders_are_excluded(industry, sic_code):
    assert screen(industry, sic_code).status == "non_compliant"
    assert matches_keyword(industry, PROHIBITED_KEYWORDS)


@pytest.mark.parametrize("sic_code", ["6035", "6036", "6141", "6153", "6159", "6162"])
def test_lender_codes_exclude_without_a_label(sic_code):
    assert screen("", sic_code).status == "non_compliant"


def test_credit_reporting_is_not_caught_by_the_credit_keywords():
    assert not matches_keyword("Services-Consumer Credit Reporting, Collection Agencies", PROHIBITED_KEYWORDS)
