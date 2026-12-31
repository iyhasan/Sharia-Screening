import json
from decimal import Decimal

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.industry import EXCLUSIONS_PATH
from sharia_screener.providers.unified_provider import UnifiedProvider
from sharia_screener.screening import PROHIBITED_KEYWORDS, matches_keyword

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


# Owner ruling 2026-12-17: card networks are excluded whatever SIC they carry.
@pytest.mark.parametrize(
    "ticker, cik, sic_code, industry",
    [
        ("V", "1403161", "7389", "Services-Business Services, NEC"),
        ("MA", "0001141391", "7389", "Services-Business Services, NEC"),
        ("AXP", "4962", "6199", "Finance Services"),
    ],
)
def test_card_networks_are_excluded_by_name(ticker, cik, sic_code, industry):
    for by_cik, by_ticker in ((cik, "TEST"), ("", ticker)):
        result = screen(industry, sic_code, ticker=by_ticker, cik=by_cik)
        assert result.status == "non_compliant"
        listed = [m for m in result.industry_matches if m["source"] == "company_list"]
        assert len(listed) == 1 and listed[0]["category"] == "card_network"
        assert "Excluded company" in result.report and "OWNER-DECISIONS" in result.report


def test_business_services_code_alone_does_not_exclude():
    result = screen("Services-Business Services, NEC", "7389", ticker="ACME", cik="1234567")
    assert result.status == "compliant"
    assert not [m for m in result.industry_matches if m["source"] == "company_list"]


def test_excluded_companies_are_well_formed_and_cited():
    companies = json.loads(EXCLUSIONS_PATH.read_text(encoding="utf-8"))["companies"]
    for key, entry in companies.items():
        assert len(key) == 10 and key.isdigit(), key
        assert entry["name"] and entry["tickers"] and entry["reason"] and entry["clause"]
        assert entry["category"] in {"card_network", "atrocity_complicity"}
        assert entry["status"] in {"proposed", "approved"}
        assert entry["sources"] and all(s["title"] and (s.get("url") or s.get("ref")) for s in entry["sources"])


# Owner ruling 2026-12-17: weapons are not prohibited in themselves. Weapons and
# defense makers screen on their ratios and carry a weapons_review flag.
@pytest.mark.parametrize(
    "industry, sic_code",
    [
        ("Guided Missiles & Space Vehicles & Parts; Aerospace & Defense", "3760"),  # LMT
        ("Ordnance & Accessories, (No Vehicles/Guided Missiles); Aerospace & Defense", "3480"),  # SWBI, RGR
        ("Ordnance & Accessories, (No Vehicles/Guided Missiles)", "3480"),
        ("Aircraft Engines & Engine Parts; Aerospace & Defense", "3724"),  # RTX
        ("", "3484"),
    ],
)
def test_weapons_makers_screen_on_ratios_with_a_review_flag(industry, sic_code):
    result = screen(industry, sic_code, name="Acme Defense Arms & Weapons Corp")
    assert result.status == "compliant"
    assert "weapons_review" in result.review_flags
    assert "Review flags: " in result.report and "weapons_review" in result.report
    assert any(m["classification"] == "review" for m in result.industry_matches)


def test_weapons_flag_survives_a_ratio_failure():
    profile = {"name": "Acme", "sector": "", "industry": "Aerospace & Defense", "sic_code": "3760"}
    financials = dict(FINANCIALS, interest_bearing_debt=900000)
    payload = {"companies": {"TEST": {"profile": profile, "financials": financials}}}
    result = ScreenEngine(LocalJsonProvider(payload)).screen("TEST")
    assert result.status == "non_compliant" and result.reason_codes == ["debt_ratio_exceeded"]
    assert result.review_flags == ["weapons_review"]


@pytest.mark.parametrize("text", ["Weapons", "Small Arms", "Firearms", "Defense", "Defense Electronics"])
def test_weapons_words_no_longer_exclude(text):
    assert not matches_keyword(text, PROHIBITED_KEYWORDS)


@pytest.mark.parametrize("text", ["Arms & Casinos Resort", "Egg Farms; Pork Products", "Defense Bank"])
def test_other_prohibited_words_still_exclude_next_to_weapons_words(text):
    assert matches_keyword(text, PROHIBITED_KEYWORDS)


def test_defense_segment_is_not_non_permissible_revenue():
    segments = [{"name": "Defense Systems", "revenue": 70}, {"name": "Casino Gaming", "revenue": 30}]
    estimate = UnifiedProvider(sec_user_agent="test")._estimate_non_permissible_from_segments(segments)
    assert estimate == Decimal("30")


def test_listed_weapons_maker_is_excluded_with_its_citation():
    result = screen("Guided Missiles & Space Vehicles & Parts; Aerospace & Defense", "3760", ticker="LMT", cik="936468")
    assert result.status == "non_compliant" and result.reason_codes == ["prohibited_activity"]
    listed = [m for m in result.industry_matches if m["source"] == "company_list"]
    assert listed[0]["category"] == "atrocity_complicity" and listed[0]["status"] == "approved"
    assert "A/HRC/59/23" in result.report
    assert "weapons_review" in result.review_flags


@pytest.mark.parametrize("ticker, cik", [("SWBI", "1092796"), ("RGR", "95029")])
def test_unlisted_firearms_makers_are_not_excluded(ticker, cik):
    result = screen("Ordnance & Accessories, (No Vehicles/Guided Missiles)", "3480", ticker=ticker, cik=cik)
    assert result.status == "compliant" and result.review_flags == ["weapons_review"]
