import copy
import json

import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener import screening
from sharia_screener.industry import TABLE_PATH, classify_industry, load_table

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


def screen(industry="", sic_code="", name="Acme Holdings"):
    profile = {"name": name, "sector": "", "industry": industry, "sic_code": sic_code}
    payload = {"companies": {"TEST": {"profile": profile, "financials": FINANCIALS}}}
    return ScreenEngine(provider=LocalJsonProvider(payload)).screen("TEST")


def matched(result, classification):
    return [m for m in result.industry_matches if m["classification"] == classification]


@pytest.mark.parametrize(
    "industry, sic_code, key",
    [
        ("Beverages - Brewers", "", "Beverages - Brewers"),
        ("Malt Beverages", "2082", "2082"),
        ("Beverages - Wineries & Distilleries", "", "Beverages - Wineries & Distilleries"),
        ("Resorts & Casinos", "", "Resorts & Casinos"),
        ("Gambling", "", "Gambling"),
        ("Racing, Including Track Operation", "7948", "7948"),
        ("National Commercial Banks", "6021", "6021"),
        ("Banks - Regional", "", "Banks - Regional"),
        ("Banks—Regional", "", "Banks - Regional"),
        ("Fire, Marine & Casualty Insurance", "6331", "6331"),
        ("Insurance - Life", "", "Insurance - Life"),
        ("Cigarettes", "2111", "2111"),
        ("Tobacco", "", "Tobacco"),
    ],
)
def test_prohibited_industry_excludes_and_names_its_entry(industry, sic_code, key):
    result = screen(industry, sic_code)
    assert result.status == "non_compliant"
    assert result.reason_codes == ["prohibited_activity"]
    hit = matched(result, "prohibited")[0]
    assert hit["key"] == key and hit["clause"] and hit["status"] == "proposed"
    assert "-> prohibited" in result.report


def test_brewer_found_by_sic_code_alone():
    # Keywords miss "Malt Beverages"; only the code lookup catches it.
    assert screen("Malt Beverages", "2082").status == "non_compliant"
    assert screen("", "02082").status == "non_compliant"


def test_mixed_industry_is_flagged_but_verdict_unchanged():
    result = screen("Grocery Stores", "5411")
    assert result.status == "compliant"
    assert result.review_flags == ["industry_needs_revenue_check"]
    assert {m["key"] for m in matched(result, "mixed")} == {"Grocery Stores", "5411"}
    assert "Grocery Stores -> mixed [proposed]" in result.report


def test_unmapped_label_and_code_are_insufficient_data():
    profile = {"name": "Acme Holdings", "sector": "", "industry": "Widgets & Gizmos", "sic_code": "1234"}
    payload = {"companies": {"TEST": {"profile": profile, "financials": FINANCIALS}}}
    result = ScreenEngine(LocalJsonProvider(payload)).screen("TEST", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert result.reason_codes == ["industry_unknown"]
    assert result.review_flags == ["industry_unmapped"]
    assert {m["key"] for m in matched(result, "unmapped")} == {"Widgets & Gizmos", "1234"}


def test_permitted_industry_has_no_flags():
    result = screen("Semiconductors & Related Devices; Semiconductors", "3674")
    assert result.status == "compliant"
    assert result.review_flags == []
    assert [m["key"] for m in result.industry_matches] == ["3674", "Semiconductors"]


def _all_permitted_table():
    table = copy.deepcopy(load_table())
    for entry in table["sic"].values():
        entry.update(classification="permitted", status="approved")
    for _source, _key, entry in table["labels"].values():
        entry.update(classification="permitted", status="approved")
    return table


def test_table_never_lets_through_a_keyword_exclusion(monkeypatch):
    permissive = _all_permitted_table()
    monkeypatch.setattr(screening, "classify_industry", lambda p: classify_industry(p, permissive))
    raw = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    cases = [(e["title"], code) for code, e in raw["sic"].items()]
    cases += [(label, "") for label in raw["yahoo_industry"]]
    excluded_by_keywords = [
        (label, code) for label, code in cases
        if screening.matches_keyword(label, screening.PROHIBITED_KEYWORDS)
    ]
    assert len(excluded_by_keywords) > 20
    for label, code in excluded_by_keywords:
        assert screen(label, code).status == "non_compliant", label


def test_table_entries_are_well_formed():
    raw = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    sec_codes = [c for c, e in raw["sic"].items() if "origin" not in e]
    assert len(sec_codes) == 444 and len(raw["yahoo_industry"]) == 145
    for entry in list(raw["sic"].values()) + list(raw["yahoo_industry"].values()):
        assert entry["status"] in {"proposed", "approved"}
        assert entry["classification"] in {"prohibited", "mixed", "permitted", "review"}
        if entry["classification"] == "prohibited":
            assert entry["clause"] and entry["reason"]
        if entry["classification"] in ("mixed", "review"):
            assert entry["reason"]
        if entry["classification"] == "review":
            assert entry["flag"] == "weapons_review"
