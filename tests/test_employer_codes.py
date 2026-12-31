import json

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.industry import EMPLOYERS_PATH
from test_company_reviews import CIK, entry
from test_industry_unknown import local, screen

TABLE = json.loads(EMPLOYERS_PATH.read_text(encoding="utf-8"))
SANDS = "270099920"


@pytest.fixture
def listed(monkeypatch):
    def give(code, share="main"):
        table = {**TABLE, "employers": {"123456789": [code, share, "ACME"]}}
        monkeypatch.setattr("sharia_screener.industry.load_employer_codes", lambda: table)
        return "12-3456789"
    return give


def test_a_casino_filed_as_a_hotel_is_excluded():
    result = screen({"sic_code": "7011", "ein": SANDS})
    assert result.status == "non_compliant" and result.reason_codes == ["prohibited_activity"]
    assert "Labor Department code 721120 Casino Hotels" in result.report
    assert "Form 5500 of LAS VEGAS SANDS CORP." in result.report and "dol.gov" in result.report


def test_a_prohibited_code_on_a_smaller_plan_only_flags(listed):
    result = screen({"sic_code": "3674", "ein": listed("522110", "part")})
    assert result.status == "compliant" and result.review_flags == ["industry_needs_revenue_check"]


def test_a_finance_code_flags_but_never_settles_a_mixed_sic_code(listed):
    ein = listed("523900")
    result = screen({"sic_code": "3674", "ein": ein})
    assert result.status == "compliant" and result.review_flags == ["industry_needs_revenue_check"]
    assert screen({"sic_code": "6798", "ein": ein}).reason_codes == ["industry_unknown"]


@pytest.mark.parametrize("ein", ["", "000000000", "999999999"])
def test_no_code_changes_nothing(ein):
    assert screen({"sic_code": "3674", "ein": ein}).review_flags == []
    assert screen({"sic_code": "6798", "ein": ein}).reason_codes == ["industry_unknown"]


def test_an_approved_review_never_lifts_a_prohibited_code():
    engine = ScreenEngine(local({"sic_code": "7011", "cik": CIK, "ein": SANDS}),
                          company_reviews={CIK: entry("permitted", "approved")})
    assert engine.screen("TEST", fail_on_insufficient_data=False).status == "non_compliant"


def test_the_table_is_well_formed_and_holds_nothing_that_could_clear_a_company():
    for code, given in TABLE["codes"].items():
        assert len(code) == 6 and given["title"] and given["reason"] and given["status"] in {"proposed", "approved"}
        assert given["classification"] in {"prohibited", "mixed"}
        assert bool(given.get("clause")) == (given["classification"] == "prohibited")
    for ein, (code, share, name) in TABLE["employers"].items():
        assert len(ein) == 9 and ein.isdigit() and code in TABLE["codes"] and share in {"main", "part"} and name
