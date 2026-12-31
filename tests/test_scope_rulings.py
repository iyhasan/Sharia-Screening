"""debt_scope and deposits_scope: what the debt and deposits figures count."""
from decimal import Decimal

import pytest

from sharia_screener.models import FigureRange
from sharia_screener.rulings import load_rulebook, resolve
from test_ruling_variants import Stub, screen

LEASES = {"debt_scope": "borrowings_and_finance_leases"}
BORROWINGS = {"debt_scope": "borrowings"}
SECURITIES = {"deposits_scope": "cash_plus_interest_bearing_securities"}


def test_the_default_adds_leases_to_debt_and_securities_to_cash():
    stub = Stub(debt_components={"finance_leases": Decimal("50")},
                deposit_components={"interest_bearing_securities": Decimal("150")})
    result = screen(stub)
    assert result.status == "compliant"
    assert result.ratios["debt_to_total_assets"] == Decimal("0.1500")
    assert result.ratios["interest_deposits_to_total_assets"] == Decimal("0.2500")
    assert result.rulings["debt_scope"]["variant"] == "borrowings_and_finance_leases"
    assert any(c.startswith("debt_scope=borrowings_and_finance_leases: ") and "Owner ruling 2026-12-31" in c
               for c in result.citations)


def test_borrowings_leaves_leases_out():
    result = screen(Stub(debt_components={"finance_leases": Decimal("500")}), rulings=BORROWINGS)
    assert (result.status, result.ratios["debt_to_total_assets"]) == ("compliant", Decimal("0.1000"))
    assert any(c.startswith("debt_scope=borrowings: AAOIFI SS 21 §3/4/2") for c in result.citations)


@pytest.mark.parametrize("rulings, field, components", [
    (LEASES, "debt_components", {"finance_leases": Decimal("250")}),
    (SECURITIES, "deposit_components", {"interest_bearing_securities": Decimal("250")}),
])
def test_a_wider_scope_adds_its_part_and_can_fail_the_screen(rulings, field, components):
    # 100 + 250 = 35% of market cap and total assets: over 30%.
    result = screen(Stub(**{field: components}), rulings=rulings)
    assert result.status == "non_compliant"
    point = next(iter(rulings))
    assert any(f"adds {next(iter(components)).replace('_', ' ')} of 250 ({point}=" in n
               for n in result.estimation_notes)


@pytest.mark.parametrize("rulings, field, part, screen_name", [
    (LEASES, "debt_components", "finance_leases", "debt"),
    (SECURITIES, "deposit_components", "interest_bearing_securities", "deposits"),
])
def test_an_unknown_part_leaves_the_screen_unknown_never_the_narrower_figure(rulings, field, part, screen_name):
    stub = Stub(**{field: {part: None}}, unknown_reasons={part: "long-term investments may hold debt securities"})
    result = screen(stub, rulings=rulings)
    assert result.status == "insufficient_data"
    reason = result.methodologies["total_assets_method"]["screens"][screen_name]["reason"]
    assert "unknown" in reason and "long-term investments may hold debt securities" in reason


def test_borrowings_over_the_limit_fail_even_when_the_leases_are_unknown():
    result = screen(Stub(interest_bearing_debt=Decimal("301"), debt_components={}))
    assert (result.status, result.reason_codes) == ("non_compliant", ["debt_ratio_exceeded"])


def test_a_provider_with_no_parts_cannot_be_screened_under_a_wider_scope():
    assert screen(Stub(debt_components={}), rulings=LEASES).status == "insufficient_data"


def test_only_the_profiles_that_count_finance_leases_follow_the_default():
    counting = {name for name in load_rulebook()["profiles"]
                if resolve(name).value("debt_scope") == "borrowings_and_finance_leases"}
    assert counting == {"owner_default", "owner_lenient", "kmi", "pure_no_riba"}


def test_the_index_profiles_count_securities():
    for profile in ("sp_djim", "msci", "ftse_yasaar", "fr_idealratings"):
        assert screen(profile=profile).rulings["deposits_scope"]["variant"] == "cash_plus_interest_bearing_securities"


@pytest.mark.parametrize("high, status", [("150", "compliant"), ("350", "insufficient_data"), (None, "insufficient_data")])
def test_known_borrowings_pass_only_when_the_most_the_leases_can_add_passes(high, status):
    leases = FigureRange(Decimal("100"), high and Decimal(high), "leases in the notes only")
    result = screen(Stub(debt_components={"finance_leases": None}, ranges={"borrowings_and_finance_leases": leases}))
    assert result.status == status
