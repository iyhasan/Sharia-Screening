import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from test_industry_table import FINANCIALS


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


# Feature 6b20c6f4, verifier findings 1-4.

@pytest.mark.parametrize(
    "label",
    [
        "Wholesale-Beer, Wine & Distilled Alcoholic Beverages",
        "Wholesale – Beer, Wine & Distilled Alcoholic Beverages",
        "Wholesale‑Beer, Wine and Distilled Alcoholic Beverages",
        "Wholesale − Beer, Wine &amp; Distilled Alcoholic Beverages",
        "wholesale-beer-wine-distilled-alcoholic-beverages",
        "  DISTILLED  &  BLENDED LIQUORS ",
    ],
)
def test_label_variants_match_their_entry(label):
    result = screen({"industry": label})
    assert result.reason_codes == ["prohibited_activity"]
    assert not [m for m in result.industry_matches if m["classification"] == "unmapped"]


@pytest.mark.parametrize("sic_code", ["2082.0", 2082, 2082.0, " 02082 "])
def test_numeric_sic_codes_match(sic_code):
    result = screen({"sic_code": sic_code})
    assert result.reason_codes == ["prohibited_activity"]
    assert result.industry_matches[0]["key"] == "2082"


def test_sic_title_with_a_semicolon_is_one_label():
    result = screen({"industry": "Heating Equip, Except Elec & Warm Air; & Plumbing Fixtures"})
    assert result.status == "compliant"
    assert [m["key"] for m in result.industry_matches] == ["3430"]


def test_joined_labels_are_still_split():
    result = screen({"industry": "Hotels & Motels; Cigarettes"})
    assert [m["key"] for m in result.industry_matches] == ["7011", "2111"]
