"""Every limit variant in the rulebook, unsupported variants, strictness per screen and 'pure' companies."""
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.exceptions import ConfigurationError
from sharia_screener.rulings import load_rulebook
from test_ruling_variants import Stub, screen

POINTS = load_rulebook()["decision_points"]
# The input each limit's numerator comes from; every denominator in Stub is 1000.
NUMERATOR = {
    "debt_threshold": "interest_bearing_debt",
    "deposits_threshold": "interest_bearing_deposits",
    "non_permissible_income_threshold": "non_permissible_income",
    "tangible_assets_minimum": "tangible_assets",
}

SCREEN = {
    "debt_threshold": "debt",
    "deposits_threshold": "deposits",
    "non_permissible_income_threshold": "non_permissible_income",
    "tangible_assets_minimum": "tangible_assets",
}


def limit_variants(numeric):
    return [
        (point, name, variant["value"])
        for point in NUMERATOR
        for name, variant in POINTS[point]["variants"].items()
        if (variant["value"] not in ("none", "0")) == numeric
    ]


def amount(value: str) -> Decimal:
    if "/" in value:
        numerator, denominator = value.split("/")
        return Decimal(numerator) / Decimal(denominator) * 1000
    return Decimal(value) * 1000


@pytest.mark.parametrize("point, variant, value", limit_variants(numeric=True))
def test_each_numeric_limit_passes_at_its_value_and_fails_past_it(point, variant, value):
    minimum = point == "tangible_assets_minimum"
    at_limit = Stub(**{NUMERATOR[point]: amount(value)})
    past_limit = Stub(**{NUMERATOR[point]: amount(value) + (Decimal("-0.01") if minimum else Decimal("0.01"))})

    assert screen(at_limit, rulings={point: variant}).status == "compliant"
    result = screen(past_limit, rulings={point: variant})
    assert result.status == "non_compliant"
    assert result.rulings[point]["variant"] == variant and result.rulings[point]["citations"]


@pytest.mark.parametrize("point, variant, value", limit_variants(numeric=False))
def test_each_no_test_or_zero_limit(point, variant, value):
    if value == "none":
        # No test: even an extreme or unknown figure passes that screen.
        extreme = Decimal("0") if point == "tangible_assets_minimum" else Decimal("990")
        for figure in (extreme, None):
            result = screen(Stub(**{NUMERATOR[point]: figure}), rulings={point: variant})
            assert result.status == "compliant", figure
        assert result.screens[SCREEN[point]]["reason"] == f"no limit under {point}={variant}"
    else:
        assert screen(Stub(**{NUMERATOR[point]: Decimal("0")}), rulings={point: variant}).status == "compliant"
        assert screen(Stub(**{NUMERATOR[point]: Decimal("0.01")}), rulings={point: variant}).status == "non_compliant"


@pytest.mark.parametrize("comparison", sorted(POINTS["limit_comparison"]["variants"]))
def test_a_zero_limit_fails_any_amount_and_passes_none_whatever_the_comparison(comparison):
    rulings = {"debt_threshold": "zero", "limit_comparison": comparison}
    assert screen(Stub(interest_bearing_debt=Decimal("0")), rulings=rulings).status == "compliant"
    assert screen(Stub(interest_bearing_debt=Decimal("0.01")), rulings=rulings).status == "non_compliant"


UNSUPPORTED = [
    (point, name) for point, spec in POINTS.items()
    for name, variant in spec["variants"].items() if variant.get("unsupported")
]


def test_the_rulebook_marks_the_positions_the_data_cannot_support():
    assert {
        ("market_cap_date", "average_36m"), ("headline_basis", "enterprise_value"),
        ("purification_gains", "average_interest_pct"), ("purification_base", "dividend_ratio"),
        ("deposits_scope", "interest_bearing_only"), ("liquid_assets_maximum", "msci_70pct"),
    } <= set(UNSUPPORTED)


@pytest.mark.parametrize("point, variant", UNSUPPORTED)
def test_choosing_an_unsupported_variant_raises_rather_than_computing_something_else(point, variant):
    reason = POINTS[point]["variants"][variant]["unsupported"]
    with pytest.raises(ConfigurationError, match=f"{point}={variant} is not supported: "):
        ScreenEngine(Stub(), rulings={point: variant})
    assert reason


@pytest.mark.parametrize("comparison, figures, status", [
    # KMI: maximums fail at the limit, minimums pass at it.
    ("exclusive_maximums", {"interest_bearing_debt": Decimal("300")}, "non_compliant"),
    ("exclusive_maximums", {"tangible_assets": Decimal("333.3")}, "compliant"),
    # FTSE Yasaar: debt and deposits fail at the limit; income and minimums pass at it.
    ("exclusive_debt_deposits", {"interest_bearing_deposits": Decimal("300")}, "non_compliant"),
    ("exclusive_debt_deposits", {"non_permissible_income": Decimal("50")}, "compliant"),
    ("exclusive_debt_deposits", {"tangible_assets": Decimal("333.3")}, "compliant"),
    ("exclusive", {"non_permissible_income": Decimal("50")}, "non_compliant"),
])
def test_strictness_at_the_limit_per_screen(comparison, figures, status):
    assert screen(Stub(**figures), rulings={"limit_comparison": comparison}).status == status


def test_pure_companies_only_sets_every_riba_limit_to_zero():
    rulings = {"mixed_companies": "forbid_any_riba"}
    result = screen(rulings=rulings)
    assert result.status == "non_compliant"
    assert set(result.reason_codes) == {"debt_ratio_exceeded", "deposit_ratio_exceeded", "non_permissible_income_exceeded"}
    for point in ("debt_threshold", "deposits_threshold", "non_permissible_income_threshold"):
        assert (result.rulings[point]["variant"], result.rulings[point]["overridden"]) == ("zero", True)
    assert "IIFA Resolution 63 (1/7), 1992 First, clause 1.3" in result.citations

    pure = Stub(interest_bearing_debt=Decimal("0"), interest_bearing_deposits=Decimal("0"), non_permissible_income=Decimal("0"))
    assert screen(pure, rulings=rulings).status == "compliant"
    # An unknown amount is not taken as zero.
    assert screen(Stub(interest_bearing_debt=Decimal("0"), interest_bearing_deposits=Decimal("0"),
                       non_permissible_income=None), rulings=rulings).status == "insufficient_data"


def test_an_override_that_contradicts_an_implied_ruling_raises():
    with pytest.raises(ConfigurationError, match="needs debt_threshold=zero, not aaoifi_30pct"):
        ScreenEngine(Stub(), rulings={"mixed_companies": "forbid_any_riba", "debt_threshold": "aaoifi_30pct"})


def test_citations_read_only_in_a_mirror_copy_say_so():
    result = screen(rulings={"limit_comparison": "exclusive"})
    assert "S&P Shariah Indices Methodology (Nov 2026) p. 7 (mirror copy)" in result.rulings["limit_comparison"]["citations"]
