"""A check on a figure known only within a range (owner ruling 2026-12-30)."""
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import CompanyProfile, FigureRange, Financials
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap
from test_unified_financials import FakeSec, build, interest_detail, sec_financials

KNOWN = {
    "interest_bearing_debt": 100, "interest_bearing_deposits": 100, "non_permissible_income": 10,
    "total_income": 1000, "total_assets": 1000, "tangible_assets": 500, "market_cap": 1000, "outstanding_shares": 10,
}


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, ranges, **changes):
        figures = {k: None if v is None else Decimal(str(v)) for k, v in {**KNOWN, **changes}.items()}
        figures.update(dict.fromkeys(ranges))
        both = {"borrowings_and_finance_leases": r for k, r in ranges.items() if k == "interest_bearing_debt"}
        securities = {"interest_bearing_securities": None if "interest_bearing_securities" in ranges else Decimal("0")}
        self.financials = Financials(
            **{k: v for k, v in figures.items() if k in KNOWN}, as_of="2026-09-30",
            balance_sheet_date=date(2026, 9, 30), income_period_end=date(2026, 9, 30),
            # The debt range stands for both readings of debt_scope: there are no leases here.
            ranges={k: FigureRange(Decimal(str(low)), None if high is None else Decimal(str(high)), "test")
                    for k, (low, high) in {**ranges, **both}.items()},
            debt_components={"finance_leases": Decimal("0")}, deposit_components=securities,
            missing_required=[k for k in ranges if k in ("interest_bearing_debt", "tangible_assets")])

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Test Co", sector="Technology", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return self.financials


def screen(ranges, rulings=None, shares_held=None, **changes):
    changes.setdefault("market_cap", 1000)
    engine = ScreenEngine(Stub(ranges, **changes), rulings=rulings or {})
    return engine.screen("TEST", fail_on_insufficient_data=False, shares_held=shares_held)


@pytest.mark.parametrize("screen_name, field, low, high, status", [
    ("debt", "interest_bearing_debt", 0, 299, "pass"),
    ("debt", "interest_bearing_debt", 0, 300, "pass"),  # exactly at the limit passes
    ("debt", "interest_bearing_debt", 0, "300.0001", "unknown"),
    ("debt", "interest_bearing_debt", 300, 400, "unknown"),
    ("debt", "interest_bearing_debt", "300.0001", 400, "fail"),
    ("debt", "interest_bearing_debt", 301, None, "fail"),  # no upper bound is needed to fail
    ("debt", "interest_bearing_debt", 0, None, "unknown"),
    ("deposits", "interest_bearing_securities", 50, 200, "pass"),  # beside 100 of cash
    ("deposits", "interest_bearing_securities", 50, "200.1", "unknown"),
    ("non_permissible_income", "non_permissible_income", 0, 50, "pass"),
    ("non_permissible_income", "non_permissible_income", 0, "50.01", "unknown"),
    # For the minimum, the low end is the worst case.
    ("tangible_assets", "tangible_assets", 300, 900, "pass"),
    ("tangible_assets", "tangible_assets", 300, None, "pass"),
    ("tangible_assets", "tangible_assets", "299.9999", 900, "unknown"),
    ("tangible_assets", "tangible_assets", 0, 299, "fail"),
    ("tangible_assets", "tangible_assets", 0, None, "unknown"),
])
def test_the_worst_end_passes_or_the_best_end_fails_or_it_is_unknown(screen_name, field, low, high, status):
    result = screen({field: (low, high)})
    assert result.screens[screen_name]["status"] == status
    assert result.status == {"pass": "compliant", "fail": "non_compliant", "unknown": "insufficient_data"}[status]
    assert bool(result.decided_from_range) is (status != "unknown")


def test_an_exclusive_limit_applies_to_the_ends_too():
    assert screen({"interest_bearing_debt": (0, 300)}, {"limit_comparison": "exclusive"}).status == "insufficient_data"


def test_each_method_reads_the_range_against_its_own_denominator():
    # 200 to 400 of 1,000 of assets is unclear; of 4,000 of market value it passes.
    result = screen({"interest_bearing_debt": (200, 400)}, market_cap=4000)
    by_method = {name: m["screens"]["debt"]["status"] for name, m in result.methodologies.items()}
    assert by_method == {"total_assets_method": "unknown", "market_cap_method": "pass"}
    assert result.status == "insufficient_data"
    assert [d["method"] for d in result.decided_from_range] == ["market_cap_method"]


def test_a_failure_in_one_method_decides_the_headline():
    result = screen({"interest_bearing_debt": (200, 400)}, market_cap=500)
    assert (result.status, result.reason_codes) == ("non_compliant", ["debt_ratio_exceeded"])


def test_a_passed_range_beside_another_unknown_stays_unknown():
    result = screen({"interest_bearing_debt": (0, 100)}, non_permissible_income=None)
    assert result.screens["debt"]["status"] == "pass"
    assert result.status == "insufficient_data"


def test_a_failed_check_decides_beside_an_unclear_required_figure():
    result = screen({"interest_bearing_debt": (200, 400)}, interest_bearing_deposits=900)
    assert (result.status, result.reason_codes) == ("non_compliant", ["deposit_ratio_exceeded"])
    assert result.screens["debt"]["status"] == "unknown"


def test_the_result_says_what_was_decided_from_a_range_and_why():
    result = screen({"interest_bearing_debt": (50, 250)})
    entry = result.decided_from_range[0]
    assert entry == {
        "check": "debt", "method": "total_assets_method", "status": "pass", "threshold": Decimal("0.30"),
        "input": "interest_bearing_debt", "low": 50, "high": 250, "low_ratio": Decimal("0.0500"),
        "high_ratio": Decimal("0.2500"), "why": "test"}
    assert result.screens["debt"]["ratio"] is None and "decided from a range" in result.screens["debt"]["reason"]
    assert "Decided from a range: debt (total_assets_method) pass" in result.report


def test_stay_unknown_keeps_the_hard_stop():
    result = screen({"interest_bearing_debt": (0, 10)}, {"unclear_figures": "stay_unknown"})
    assert (result.status, result.decided_from_range) == ("insufficient_data", [])
    assert "range" not in result.screens["debt"]
    with pytest.raises(UpstreamDataError):
        ScreenEngine(Stub({"interest_bearing_debt": (0, 10)}), rulings={"unclear_figures": "stay_unknown"}).screen("TEST")


def test_purification_of_a_range_is_a_maximum_and_never_exact():
    result = screen({"non_permissible_income": (0, "10.01")}, shares_held=Decimal("5"))
    assert result.status == "compliant"
    assert result.purification["status"] == "maximum"
    most = result.purification["maximum"]
    assert most["non_permissible_income"] == Decimal("10.01") and most["wash_percentage"] == Decimal("1.01")
    assert most["wash_amount_per_share"] >= Decimal("1.001") and most["investor_wash_amount"] >= Decimal("5.005")
    assert (result.wash_percentage, result.wash_amount_per_share) == (None, None)
    assert "at most" in result.report


def test_the_maximum_per_share_is_unknown_without_a_share_count():
    most = screen({"non_permissible_income": (0, 10)}, outstanding_shares=None).purification["maximum"]
    assert most["wash_amount_per_share"] is None and most["wash_percentage"] == 1


def test_a_range_must_run_upwards_from_zero():
    for low, high in ((5, 4), (-1, 4)):
        with pytest.raises(ValueError):
            FigureRange(Decimal(low), Decimal(high), "")


def unified(sheets=(), captions=(), lines=(), **sec):
    provider = build(FakeSec(sec_financials(**sec), [{"name": "Tools", "revenue": Decimal("1000")}]))
    provider.linkbases = type("Filed", (), {
        "balance_sheets": lambda self, ticker, day: list(sheets), "captions": lambda self, filing, tag: list(captions),
        "income_statement_lines": lambda self, filing, tags: list(lines)})()
    return ScreenEngine(provider).screen("TEST", fail_on_insufficient_data=False)


BOUND = {"interest_income_detail": interest_detail(None, upper_bound={
    "tag": "InterestAndOtherIncome", "value": Decimal("20"), "strict": True})}


@pytest.mark.parametrize("captions, lines, status", [
    (["Interest income"], [["InterestAndOtherIncome", "Revenues"]], "pass"),
    (["Interest income, net"], [["InterestAndOtherIncome", "Revenues"]], "unknown"),
    (["Interest income"], [["InterestAndOtherIncome", "InterestAndDividendIncomeOperating"]], "unknown"),
    (["Interest income"], [], "unknown"),
])
def test_a_wider_income_line_bounds_interest_only_when_the_filing_shows_it_holds_it_all(captions, lines, status):
    assert unified(captions=captions, lines=lines, **BOUND).screens["non_permissible_income"]["status"] == status


def test_a_lone_instrument_never_passes_debt_and_does_not_undo_another_failure():
    # VTR without its combined total: 17 of commercial paper, liabilities of 1,500 of 2,000.
    lone = dict(interest_bearing_debt=Decimal("17"), debt_unproven="other debt may be left out",
                debt_components=[("CommercialPaper", Decimal("17"))], finance_leases=Decimal("0"),
                balance_figures={"Liabilities": Decimal("1500"), "CommercialPaper": Decimal("17")})
    result = unified(**lone)
    assert (result.status, result.screens["debt"]["status"]) == ("insufficient_data", "unknown")
    assert result.screens["debt"]["range"]["low"] == 17
    failed = unified(**lone, tangible_assets=Decimal("100"))
    assert (failed.status, failed.reason_codes) == ("non_compliant", ["tangible_assets_below_threshold"])
