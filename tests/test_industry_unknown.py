import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.exceptions import UpstreamDataError
from tests.test_industry_table import FINANCIALS
from tests.test_unified_profile import provider  # noqa: F401  (fixture)


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


# Bug 6b231320: no industry never passes the sector screen.

def test_casino_with_only_its_mixed_sec_sic_is_insufficient_data(provider):
    unified = provider({})  # Yahoo answers with no industry
    result = ScreenEngine(unified).screen("LVS", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert result.reason_codes == ["industry_unknown"]
    assert result.missing_inputs == ["industry"]
    assert result.citations == ["AAOIFI §2/1, §3/4/1"]
    assert [(m["key"], m["classification"], m["from"]) for m in result.industry_matches] == [
        ("7011", "mixed", "SEC submissions (sic, sicDescription)")
    ]


def test_unknown_industry_raises_when_failing_on_insufficient_data(provider):
    with pytest.raises(UpstreamDataError, match="Industry of LVS is unknown") as exc:
        ScreenEngine(provider({})).screen("LVS")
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


def test_mixed_sic_with_a_finer_label_keeps_todays_flagged_pass():
    result = screen({"sic_code": "5411", "industry": "Grocery Stores"})
    assert result.status == "compliant"
    assert result.review_flags == ["industry_needs_revenue_check"]
