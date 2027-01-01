import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.exceptions import UpstreamDataError
from test_industry_table import FINANCIALS
from test_unified_profile import provider  # noqa: F401  (fixture)


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


# Bug 6b231320: no industry never passes the sector screen.

MIXED = {"industry": "Hotels & Motels", "sic_code": "7011"}


def test_a_mixed_sic_alone_is_insufficient_data():
    result = screen(MIXED)
    assert result.status == "insufficient_data"
    assert result.reason_codes == ["industry_unknown"]
    assert result.missing_inputs == ["industry"]
    assert result.citations == ["AAOIFI §2/1, §3/4/1"]


def test_casino_behind_a_mixed_sic_is_never_passed(provider):
    result = ScreenEngine(provider()).screen("LVS", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data" and result.reason_codes == ["industry_unknown"]
    assert [(m["source"], m["key"], m["classification"]) for m in result.industry_matches] == [
        ("sic", "7011", "mixed"),
    ]


@pytest.mark.parametrize("strict", [True, False])
def test_a_failed_check_decides_without_the_industry(strict):
    owing = {**FINANCIALS, "interest_bearing_debt": FINANCIALS["total_assets"]}
    result = ScreenEngine(local(MIXED, owing)).screen("TEST", fail_on_insufficient_data=strict)
    assert (result.status, result.reason_codes) == ("non_compliant", ["debt_ratio_exceeded"])
    assert result.review_flags == ["industry_needs_revenue_check", "industry_unknown"]
    assert "the failed check decides without it" in result.report
    assert result.screens["non_permissible_income"]["status"] == "unknown"
    assert result.ratios["debt_to_market_cap"] is not None and result.ratios["non_permissible_income_pct"] is None
    assert {m["screens"]["non_permissible_income"]["status"] for m in result.methodologies.values()} == {"unknown"}


def test_the_figures_are_shown_but_give_no_verdict():
    result = screen(MIXED)
    assert {k: s["status"] for k, s in result.screens.items()} == {
        "debt": "pass", "deposits": "pass", "non_permissible_income": "unknown", "tangible_assets": "pass"}
    assert "sells is not known" in result.screens["non_permissible_income"]["reason"]
    assert not result.compliant and set(result.ratios.values()) == {None}
    assert result.purification["status"] == "unknown" and result.wash_percentage is None
    assert "not a verdict: debt pass" in result.report
    assert screen(MIXED, None).screens == {} and screen(MIXED, None).methodologies == {}


def test_both_measures_are_shown_and_neither_reads_compliant():
    result = screen(MIXED)
    assert set(result.methodologies) == {"total_assets_method", "market_cap_method"}
    for method in result.methodologies.values():
        assert (method["compliant"], method["status"]) == (False, "insufficient_data")
        assert method["reason_codes"] == ["industry_unknown"]
        assert method["screens"]["debt"]["status"] == "pass" and method["screens"]["debt"]["ratio"] is not None
        assert method["screens"]["non_permissible_income"]["status"] == "unknown"
        assert method["ratios"]["non_permissible_income_pct"] is None


def test_a_measure_that_does_not_decide_keeps_its_own_failure():
    owing = {**FINANCIALS, "interest_bearing_debt": FINANCIALS["total_assets"], "market_cap": "1000000000000000"}
    result = ScreenEngine(local(MIXED, owing), rulings={"headline_basis": "market_cap_only"}).screen(
        "TEST", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert result.methodologies["total_assets_method"]["status"] == "non_compliant"
    assert result.methodologies["market_cap_method"]["status"] == "insufficient_data"


def test_unknown_figures_leave_the_industry_as_the_reason():
    assert screen(MIXED, None).reason_codes == ["industry_unknown"]


def test_unknown_industry_raises_when_failing_on_insufficient_data():
    with pytest.raises(UpstreamDataError, match="Industry of TEST is unknown") as exc:
        ScreenEngine(local(MIXED)).screen("TEST")
    assert exc.value.missing_inputs == ["industry"]


@pytest.mark.parametrize(
    "profile",
    [
        {},
        {"sector": "Consumer Cyclical"},
        {"industry": "Widgets"},
        {"industry": "Hotels & Motels", "sic_code": "7011"},
        {"sic_code": "2080"},
    ],
)
def test_profile_without_a_known_industry_never_passes(profile):
    result = screen(profile)
    assert result.status == "insufficient_data"
    assert result.reason_codes == ["industry_unknown"]


def test_permitted_sic_code_alone_is_enough():
    result = screen({"sic_code": "3674"})
    assert result.status == "compliant"


def test_a_mixed_code_beside_a_known_industry_only_flags():
    result = screen({"sic_code": "5411", "industry": "Services-Prepackaged Software"})
    assert result.status == "compliant"
    assert result.review_flags == ["industry_needs_revenue_check"]
