import json

import pytest

from sharia_screener.industry import COMPANIES_PATH, company_review, load_exclusions
from sharia_screener.models import CompanyProfile
from test_industry_unknown import screen

COMPANIES = json.loads(COMPANIES_PATH.read_text(encoding="utf-8"))["companies"]
PLD, FMX, VICI = "1045609", "1061736", "1705696"


@pytest.fixture
def approved(monkeypatch):
    listed = {k: {**v, "status": "approved"} for k, v in COMPANIES.items()}
    monkeypatch.setattr(
        "sharia_screener.industry.load_exclusions",
        lambda path=None: listed if path == COMPANIES_PATH else load_exclusions(),
    )


def test_entries_are_well_formed_and_cite_a_filing():
    for key, entry in COMPANIES.items():
        assert len(key) == 10 and key.isdigit(), key
        assert entry["name"] and entry["tickers"] and entry["category"] and entry["reason"]
        assert entry["classification"] in {"prohibited", "mixed", "permitted", "review"}
        assert bool(entry.get("clause")) == (entry["classification"] == "prohibited"), key
        assert entry["status"] in {"proposed", "approved"}
        assert entry["sources"][0]["url"].startswith("https://www.sec.gov/Archives/edgar/data/")


def test_a_prohibited_reading_excludes_at_once():
    result = screen({"sic_code": "6798", "cik": VICI})
    assert result.status == "non_compliant" and result.reason_codes == ["prohibited_activity"]
    assert "Annual report of" in result.report and "sec.gov/Archives" in result.report


@pytest.mark.parametrize("sic, cik", [("6798", PLD), ("2086", FMX)])
def test_any_other_proposed_reading_keeps_the_industry_unknown(sic, cik):
    # 2086 alone would pass; the reading says the company also sells beer.
    result = screen({"sic_code": sic, "cik": cik})
    assert result.status == "insufficient_data" and result.reason_codes == ["industry_unknown"]
    assert "not approved" in result.report


def test_an_approved_permitted_reading_settles_a_mixed_code(approved):
    result = screen({"sic_code": "6798", "cik": PLD})
    assert result.status == "compliant" and result.review_flags == []


def test_an_approved_mixed_reading_passes_with_the_revenue_flag(approved):
    result = screen({"sic_code": "2086", "cik": FMX})
    assert result.status == "compliant" and result.review_flags == ["industry_needs_revenue_check"]


def test_an_approved_reading_never_lifts_another_exclusion(approved):
    result = screen({"sic_code": "6022", "cik": PLD})
    assert result.status == "non_compliant"


def test_a_reused_ticker_excludes_but_never_clears():
    def profile(ticker):
        return CompanyProfile(ticker=ticker, name="X", sector="", industry="", cik="999")

    assert company_review(profile("VICI"))
    assert not company_review(profile("PLD"))


def test_a_weapons_reading_flags_without_settling_the_industry():
    general_dynamics = {"cik": "40533"}
    result = screen({"sic_code": "3730", **general_dynamics})
    assert result.status == "compliant" and result.review_flags == ["weapons_review"]
    assert screen({"sic_code": "7011", **general_dynamics}).reason_codes == ["industry_unknown"]


@pytest.mark.parametrize("sic", ["3721", "3724", "3728", "3812"])
def test_aircraft_and_guidance_codes_carry_the_weapons_flag(sic):
    result = screen({"sic_code": sic})
    assert result.status == "compliant" and result.review_flags == ["weapons_review"]
