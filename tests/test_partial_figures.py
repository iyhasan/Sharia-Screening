"""A missing required figure hides none of the figures found, has its own reason, and never gives a compliant verdict."""
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.exceptions import UpstreamDataError
from test_unified_financials import FakeSec, FakeYahoo, build, sec_financials


def screen(yahoo=None, **sec):
    unified = build(FakeSec(sec_financials(**sec)), yahoo)
    return unified.get_financials("TEST"), ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)


def reasons(result):
    return {u["input"]: u["reason"] for u in result.unknown_inputs}


def test_every_figure_found_is_shown_with_the_checks_it_allows():
    # SPCX: a balance sheet, but no annual income yet.
    figures, result = screen(total_income=None, income_period_end=None, interest_income_detail=None,
                             as_of="balance sheet 2026-09-30")

    assert (figures.interest_bearing_debt, figures.total_assets, figures.interest_bearing_deposits) == (100, 2000, 50)
    assert (result.status, result.reason_codes) == ("insufficient_data", ["missing_required_data"])
    assert {k: s["status"] for k, s in result.screens.items()} == {
        "debt": "pass", "deposits": "pass", "non_permissible_income": "unknown", "tangible_assets": "pass"}
    assert result.ratios["debt_to_total_assets"] == Decimal("0.0500")
    assert result.missing_inputs == ["total_income", "non_permissible_income"]


def test_each_missing_figure_has_its_own_reason():
    _, result = screen(total_income=None, income_period_end=None, interest_income_detail=None,
                       interest_bearing_debt=None, debt_problem="the reported debt totals overlap")

    assert reasons(result)["interest_bearing_debt"] == "the reported debt totals overlap"
    assert "full-year revenue" in reasons(result)["total_income"] and "debt" not in reasons(result)["total_income"]


@pytest.mark.parametrize("missing", ["total_income", "interest_bearing_debt"])
def test_a_failed_check_decides_beside_a_missing_required_figure(missing):
    # Owner ruling 2026-12-31: whatever the missing figure is, it cannot undo the failure.
    _, result = screen(**{missing: None}, tangible_assets=Decimal("100"))

    assert (result.status, result.reason_codes) == ("non_compliant", ["tangible_assets_below_threshold"])
    assert missing in result.missing_inputs
    assert result.purification["status"] == "not_applicable"


def test_a_failed_check_in_one_method_leaves_the_other_method_open():
    _, result = screen(FakeYahoo(market={"market_cap": Decimal("100"), "shares_outstanding": Decimal("10")}),
                       tangible_assets=None)

    assert result.status == "non_compliant"
    assert result.methodologies["total_assets_method"]["status"] == "insufficient_data"
    assert result.methodologies["market_cap_method"]["status"] == "non_compliant"


def test_a_failed_check_does_not_decide_on_stale_statements():
    _, result = screen(interest_bearing_debt=None, tangible_assets=Decimal("100"),
                       balance_sheet_date="2024-09-30", income_period_end="2024-09-30")
    assert result.status == "insufficient_data"


def test_a_ticker_sec_knows_nothing_about_names_every_figure():
    unified = build(FakeSec({}))
    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)

    assert result.reason_codes == ["missing_required_data"]
    assert {"interest_bearing_debt", "total_income", "total_assets", "tangible_assets", "as_of"} <= set(
        result.missing_inputs)
    assert reasons(result)["total_assets"] == "SEC has no XBRL company facts for this ticker"


def test_stale_statements_still_name_the_missing_figure():
    _, result = screen(interest_bearing_debt=None, balance_sheet_date="2024-09-30", income_period_end="2024-09-30")

    assert result.reason_codes == ["missing_required_data", "stale_financials"]
    assert result.missing_inputs == ["interest_bearing_debt"]


@pytest.mark.parametrize("change, name", [
    ({"interest_bearing_debt": None}, "interest_bearing_debt"),
    ({"balance_sheet_date": None, "total_assets": None}, "total_assets"),
])
def test_a_missing_required_figure_raises_when_asked_to(change, name):
    with pytest.raises(UpstreamDataError, match=name) as error:
        ScreenEngine(build(FakeSec(sec_financials(**change)))).screen("TEST")
    assert name in error.value.missing_inputs


def test_a_missing_market_cap_has_its_own_reason():
    figures, _ = screen(FakeYahoo(market={"market_cap": None, "shares_outstanding": Decimal("94")}))
    assert figures.missing_required == ["market_cap"]
    assert figures.unknown_reasons["market_cap"] == "Yahoo Finance gives no market cap"
