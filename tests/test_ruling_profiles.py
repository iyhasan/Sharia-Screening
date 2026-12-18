"""Named profiles, and the two citation fixes from the rulings research."""
from decimal import Decimal

import pytest

from sharia_screener.rulings import load_rulebook, resolve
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
    result = screen(profile="aaoifi_ss21", rulings={"tangible_scope": "physical_only", "market_cap_date": "provider_current"})
    # Choosing the profile's own variant is no override, so the notes stay.
    assert result.rulings["market_cap_date"]["profile_deviation"]
    assert screen(profile="al_rajhi").rulings["headline_basis"]["profile_deviation"]
    result = screen(profile="al_rajhi", rulings={"headline_basis": "market_cap_only"})
    assert result.rulings["headline_basis"]["overridden"] is True
    assert result.rulings["headline_basis"]["profile_deviation"] is None


# A depressed share price: debt is 20% of total assets but twice the market cap.
DEPRESSED = dict(interest_bearing_debt=Decimal("200"), interest_bearing_deposits=Decimal("10"), market_cap=Decimal("100"))


@pytest.mark.parametrize("profile, figures, status", [
    ("owner_default", {"tangible_assets": Decimal("300")}, "non_compliant"),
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
    assert result.rulings["deposits_scope"]["variant"] == "cash_and_equivalents"
    scope = next(c for c in result.citations if c.startswith("deposits_scope="))
    assert scope.startswith("deposits_scope=cash_and_equivalents: S&P Shariah Indices Methodology (Nov 2026) p. 7")
    assert "AAOIFI" not in scope
