"""Named profiles, and the two citation fixes from the rulings research."""
import json
from decimal import Decimal

import pytest

from sharia_screener.rulings import RULEBOOK_PATH, load_rulebook, resolve
from test_ruling_variants import Stub, screen

PROFILES = sorted(load_rulebook()["profiles"])


@pytest.mark.parametrize("profile", PROFILES)
def test_every_profile_cites_every_decision_and_stamps_its_deviations(profile):
    result = screen(profile=profile)
    assert result.profile == profile
    spec = load_rulebook()["profiles"][profile]
    for point, decision in result.rulings.items():
        assert decision["citations"] and not decision["overridden"], point
        assert decision["profile_deviation"] == spec.get("deviations", {}).get(point)
    if spec.get("deviations"):
        assert "Not the profile source's own method: " in result.report


def test_owner_default_is_still_the_default():
    assert resolve().profile == "owner_default"
    assert screen().rulings == screen(profile="owner_default").rulings


def test_a_deviation_note_is_dropped_once_the_decision_is_overridden():
    result = screen(profile="aaoifi_ss21", rulings={"tangible_scope": "physical_only", "market_cap_date": "statement_date"})
    # Choosing the profile's own variant is no override, so the notes stay.
    assert result.rulings["market_cap_date"]["profile_deviation"]
    assert screen(profile="al_rajhi").rulings["headline_basis"]["profile_deviation"]
    result = screen(profile="al_rajhi", rulings={"headline_basis": "market_cap_only"})
    assert result.rulings["headline_basis"]["overridden"] is True
    assert result.rulings["headline_basis"]["profile_deviation"] is None


# A depressed share price: debt is 20% of total assets but twice the market cap.
DEPRESSED = dict(interest_bearing_debt=Decimal("200"), interest_bearing_deposits=Decimal("10"), market_cap=Decimal("100"))


@pytest.mark.parametrize("profile, figures, status", [
    ("owner_default", {"tangible_assets": Decimal("300")}, "compliant"),
    ("owner_default", {"tangible_assets": Decimal("299.99")}, "non_compliant"),
    ("aaoifi_ss21", {"tangible_assets": Decimal("300")}, "compliant"),  # cl. 3/19: 30%
    ("aaoifi_ss21", DEPRESSED, "non_compliant"),  # market cap decides
    ("albilad", DEPRESSED, "compliant"),  # total assets decide
    ("sp_djim", {"interest_bearing_debt": Decimal("300")}, "non_compliant"),  # "less than" 30%
    ("sp_djim", {"tangible_assets": Decimal("0")}, "compliant"),  # no tangible test
    ("fr_idealratings", {"interest_bearing_debt": Decimal("300")}, "compliant"),  # "should not exceed"
    ("msci", {"interest_bearing_debt": Decimal("333.3")}, "compliant"),
    ("msci", {"interest_bearing_debt": Decimal("333.31")}, "non_compliant"),
    ("ftse_yasaar", {"interest_bearing_debt": Decimal("333.33")}, "non_compliant"),
    ("ftse_yasaar", {"non_permissible_income": Decimal("50")}, "compliant"),
    ("sc_malaysia", {"interest_bearing_debt": Decimal("330")}, "non_compliant"),
    ("sc_malaysia", {"interest_bearing_debt": Decimal("329.99")}, "compliant"),
    ("kmi", {"tangible_assets": Decimal("250")}, "compliant"),
    ("kmi", {"tangible_assets": Decimal("249.99")}, "non_compliant"),
    ("al_rajhi", {"interest_bearing_deposits": Decimal("900")}, "compliant"),  # no deposits test
    ("al_rajhi", {"interest_bearing_debt": Decimal("330")}, "compliant"),
    ("ojk", {"interest_bearing_debt": Decimal("450")}, "compliant"),
    ("ojk", {"interest_bearing_debt": Decimal("450.01")}, "non_compliant"),
    ("pure_no_riba", {}, "non_compliant"),
    ("pure_no_riba", {"interest_bearing_debt": Decimal("0"), "interest_bearing_deposits": Decimal("0"),
                      "non_permissible_income": Decimal("0")}, "compliant"),
])
def test_profile_verdicts(profile, figures, status):
    assert screen(Stub(**figures), profile=profile).status == status


# Bug 6b254e277854e197ae6e8854: the total-assets method was labelled AAOIFI.
ALBILAD = "Bank Albilad Shari'ah Board, al-Dawabit al-Mustakhlasa (2013) rule 505, p. 154 (total assets)"


@pytest.mark.parametrize("basis, cited", [("both_must_pass", True), ("total_assets_only", True), ("market_cap_only", False)])
def test_the_total_assets_method_is_named_and_cited_for_its_source(basis, cited):
    result = screen(rulings={"headline_basis": basis})
    assert set(result.methodologies) == {"total_assets_method", "market_cap_method"}
    assert (ALBILAD in result.citations) is cited
    assert "Methodologies (" in result.report and "aaoifi_book_method" not in result.report


# Bug 6b254e277854e197ae6e8852: deposits are all cash, cited as AAOIFI's interest-bearing deposits.
def test_the_deposits_scope_is_cited_beside_the_deposits_limit():
    result = screen()
    assert result.rulings["deposits_scope"]["variant"] == "cash_plus_interest_bearing_securities"
    scope = next(c for c in result.citations if c.startswith("deposits_scope="))
    assert scope.startswith("deposits_scope=cash_plus_interest_bearing_securities: S&P Shariah Indices Methodology (Nov 2026) p. 7")
    assert "AAOIFI" not in scope


# The rulebook cites only what each source says (docs/RULINGS.md).
RAW = json.loads(RULEBOOK_PATH.read_text(encoding="utf-8"))


def all_variants():
    for point, spec in RAW["decision_points"].items():
        for name, variant in spec["variants"].items():
            yield point, name, variant


def test_every_citation_names_a_register_key_and_a_clause():
    for point, name, variant in all_variants():
        for citation in variant["citations"]:
            assert set(citation) == {"key", "clause"}, (point, name, citation)
            assert citation["key"] in RAW["sources"] and citation["clause"], (point, name)


def test_the_owner_is_labelled_as_the_owner_not_as_a_fiqh_source():
    assert RAW["sources"]["OWNER"]["status"] == "OWNER"


# Positions docs/RULINGS.md attributes to the owner alone: no external source sets them.
OWNER_ONLY = {
    ("undisclosed_interest", "stay_unknown"),
    ("statement_age", "max_18_months"), ("headline_basis", "both_must_pass"),
    ("tangible_assets_minimum", "one_third_4dp"), ("market_cap_date", "provider_current"),
    ("sector_list", "owner"), ("purification_share_basis", "normalized"),
    ("unclear_figures", "stay_unknown"),
}
# Owner rulings that docs/RULINGS.md also finds in an external source (§6, §7, §9, §10).
OWNER_AND_SOURCES = {
    ("tangible_scope", "physical_only"), ("limit_comparison", "inclusive"),
    ("unknown_data", "unknown_is_not_zero"), ("purification_share_basis", "equal_weight"),
}


def test_owner_positions_cite_the_owner_alone_unless_the_research_found_a_source():
    for point, name, variant in all_variants():
        keys = {c["key"] for c in variant["citations"]}
        if (point, name) in OWNER_ONLY:
            assert keys == {"OWNER"}, (point, name)
        elif "OWNER" in keys:
            assert (point, name) in OWNER_AND_SOURCES, (point, name)


def test_al_usaimi_is_not_cited_for_zero_tolerance_of_all_non_permissible_income():
    zero = RAW["decision_points"]["non_permissible_income_threshold"]["variants"]["zero"]
    assert "OSAIMI" not in {c["key"] for c in zero["citations"]}
    assert "al-Usaimi" in zero["description"]


@pytest.mark.parametrize("profile", PROFILES)
def test_every_deviation_says_which_way_it_cuts(profile):
    for point, note in RAW["profiles"][profile].get("deviations", {}).items():
        assert note.startswith(("Stricter", "Looser", "Either way")), (profile, point)


def test_the_report_names_where_a_profile_can_be_looser_than_its_source():
    result = screen(profile="kmi")
    assert result.rulings["npi_scope"]["profile_deviation"].startswith("Looser: ")
    assert "Can be looser than the source of profile kmi on: " in result.report
    assert "npi_scope" in result.report.split("Can be looser")[1]
    assert "Can be looser" not in screen(profile="al_rajhi").report


@pytest.mark.parametrize("profile", ["msci", "kmi", "ojk", "sc_malaysia", "aaoifi_ss21"])
def test_profiles_whose_income_denominator_is_larger_than_computed_say_so(profile):
    assert screen(profile=profile).rulings["npi_denominator"]["profile_deviation"].startswith("Stricter: ")


@pytest.mark.parametrize("profile", ["sp_djim", "msci", "fr_idealratings"])
def test_index_profiles_divide_by_revenue_plus_interest(profile):
    assert screen(profile=profile).rulings["npi_denominator"]["variant"] == "revenue_plus_interest"


def test_msci_m_follows_msci_on_everything_but_the_market_cap_basis():
    # Both apply MSCI's Islamic methodology; only the denominator differs (M-Series: average market cap).
    msci, msci_m = resolve("msci"), resolve("msci_m")
    for point in ("debt_threshold", "deposits_threshold", "deposits_scope", "non_permissible_income_threshold",
                  "npi_denominator", "tangible_assets_minimum", "limit_comparison"):
        assert msci_m.decisions[point].variant == msci.decisions[point].variant, point
