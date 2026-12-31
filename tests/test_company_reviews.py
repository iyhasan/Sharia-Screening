import json
import sys

import pytest

from sharia_screener import ScreenEngine, screen_many, screen_ticker
from sharia_screener.cli import main
from sharia_screener.exceptions import ValidationError
from test_industry_unknown import local

CIK = "1045609"


def entry(classification, status="proposed", **changes):
    extra = {"prohibited": {"clause": "AAOIFI §2/1"}, "review": {"flag": "weapons_review"}}
    return {
        "name": "Acme", "tickers": ["ACME"], "classification": classification, "category": "x",
        "reason": "Does things", "sources": [{"title": "Form 10-K", "url": "https://www.sec.gov/x"}],
        "status": status, **extra.get(classification, {}), **changes,
    }


def screen(sic, reviews, cik=CIK):
    engine = ScreenEngine(local({"sic_code": sic, "cik": cik}), company_reviews=reviews)
    return engine.screen("TEST", fail_on_insufficient_data=False)


def outcome(result):
    return result.status, result.reason_codes, result.review_flags


@pytest.mark.parametrize("status", ["proposed", "approved"])
def test_a_prohibited_review_excludes_at_once(status):
    result = screen("3674", {CIK: entry("prohibited", status)})
    assert result.status == "non_compliant" and result.reason_codes == ["prohibited_activity"]
    assert "Company review of Acme" in result.report and "https://www.sec.gov/x" in result.report


@pytest.mark.parametrize("classification", ["mixed", "permitted"])
@pytest.mark.parametrize("sic", ["6798", "3674"])
def test_a_proposed_review_keeps_the_industry_unknown(classification, sic):
    result = screen(sic, {CIK: entry(classification)})
    assert result.status == "insufficient_data" and result.reason_codes == ["industry_unknown"]


def test_an_approved_review_settles_a_mixed_code():
    assert outcome(screen("6798", {CIK: entry("permitted", "approved")})) == ("compliant", [], [])


def test_an_approved_mixed_review_clears_nothing_without_sales_figures():
    result = screen("3674", {CIK: entry("mixed", "approved")})
    assert outcome(result) == ("insufficient_data", ["industry_unknown"], ["industry_needs_revenue_check"])
    assert "cites no sales figures" in result.report


def test_an_approved_review_never_lifts_another_exclusion():
    assert screen("6022", {CIK: entry("permitted", "approved")}).status == "non_compliant"


def test_a_weapons_review_flags_without_settling_the_industry():
    reviews = {CIK: entry("review", "approved")}
    assert outcome(screen("3674", reviews)) == ("compliant", [], ["weapons_review"])
    assert screen("7011", reviews).reason_codes == ["industry_unknown"]


def test_a_reused_ticker_excludes_but_never_clears():
    assert screen("3674", {CIK: entry("prohibited", tickers=["test"])}, cik="9").status == "non_compliant"
    assert screen("6798", {CIK: entry("permitted", "approved", tickers=["TEST"])}, cik="9").reason_codes == [
        "industry_unknown"]


def test_cik_padding_does_not_matter():
    assert screen("6798", {CIK.zfill(10): entry("permitted", "approved")}).status == "compliant"


@pytest.mark.parametrize("reviews", [
    [entry("permitted")],
    {"ACME": entry("permitted")},
    {CIK: entry("permitted"), "000" + CIK: entry("prohibited")},
    {CIK: "permitted"},
    {CIK: entry("halal")},
    {CIK: entry("permitted", "aproved")},
    {CIK: entry("permitted", sources=[])},
    {CIK: entry("permitted", sources=[{"title": "Form 10-K"}])},
    {CIK: entry("permitted", tickers="ACME")},
    {CIK: entry("prohibited", clause="")},
    {CIK: entry("review", flag=None)},
])
def test_a_malformed_review_stops_before_any_screen(reviews):
    with pytest.raises(ValidationError):
        ScreenEngine(local({}), company_reviews=reviews)


def test_the_api_and_the_command_line_take_reviews(tmp_path, monkeypatch, capsys):
    reviews = {CIK: entry("permitted", "approved")}
    provider = local({"sic_code": "6798", "cik": CIK})
    assert screen_ticker("TEST", provider, company_reviews=reviews).status == "compliant"
    assert screen_many(["TEST"], provider, company_reviews=reviews)[0].status == "compliant"

    listed = tmp_path / "reviews.json"
    listed.write_text(json.dumps({"about": "mine", "companies": reviews}))
    company = {"profile": {"name": "Acme", "sector": "", "industry": "", "sic_code": "6798", "cik": CIK}}
    monkeypatch.setattr(sys, "argv", [
        "x", "--ticker", "TEST", "--json", json.dumps({"companies": {"TEST": company}}),
        "--company-reviews", str(listed)])
    with pytest.raises(SystemExit):
        main()
    result = json.loads(capsys.readouterr().out)["results"][0]
    assert "industry_unknown" not in result["reason_codes"]
    assert [m["source"] for m in result["industry_matches"]] == ["sic", "company_review"]


@pytest.mark.parametrize("sic", ["3721", "3724", "3728", "3812"])
def test_aircraft_and_guidance_codes_carry_the_weapons_flag(sic):
    assert outcome(screen(sic, None)) == ("compliant", [], ["weapons_review"])
