"""Each variant of each decision point in the rulebook changes the screen as it says."""
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import CompanyProfile, Financials, ShareClass, ShareClasses
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap

TODAY = date(2026, 12, 18)
CLEAN = {
    "market_cap": Decimal("1000"),
    "interest_bearing_debt": Decimal("100"),
    "interest_bearing_deposits": Decimal("100"),
    "total_income": Decimal("1000"),
    "non_permissible_income": Decimal("10"),
    "total_assets": Decimal("1000"),
    "tangible_assets": Decimal("500"),
    "outstanding_shares": Decimal("100"),
    # The parts the leases and securities scope variants add: none here.
    "debt_components": {"finance_leases": Decimal("0")},
    "deposit_components": {"interest_bearing_securities": Decimal("0")},
    "interest_income_outside_revenue": Decimal("0"),
}


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, balance_sheet_date=date(2026, 9, 30), share_classes=None, **overrides):
        self.figures = {**CLEAN, **overrides}
        self.balance_sheet_date = balance_sheet_date
        self.share_classes = share_classes

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Clean Co", sector="Technology", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return Financials(**self.figures, as_of=str(self.balance_sheet_date),
                          balance_sheet_date=self.balance_sheet_date, share_classes=self.share_classes)


def screen(stub=None, **engine_kwargs):
    engine = ScreenEngine(stub or Stub(), today=TODAY, **engine_kwargs)
    return engine.screen("T", shares_held=Decimal("10"), fail_on_insufficient_data=False)


@pytest.mark.parametrize("variant, tangible, status", [
    ("one_third_4dp", "333.3", "compliant"),
    ("exact_one_third", "333.3", "non_compliant"),  # 0.3333 is under exactly one third
    ("exact_one_third", "333.4", "compliant"),
    ("thirty_percent", "300", "compliant"),
    ("thirty_percent", "299.9", "non_compliant"),
])
def test_tangible_assets_minimum_variants(variant, tangible, status):
    result = screen(Stub(tangible_assets=Decimal(tangible)), rulings={"tangible_assets_minimum": variant})
    assert result.status == status


def test_a_non_default_variant_cites_its_own_clause_not_the_default_one():
    result = screen(rulings={"tangible_assets_minimum": "kmi_25pct"})
    assert result.profile == "owner_default"
    tangible = result.rulings["tangible_assets_minimum"]
    assert tangible["citations"] == ["Pakistan Stock Exchange KMI indices brochure §1.1.1"] and tangible["pending_source"] is None
    assert "Pakistan Stock Exchange KMI indices brochure §1.1.1" in result.citations
    assert "AAOIFI SS 21 cl. 3/19, p. 567" not in result.citations


@pytest.mark.parametrize("comparison, debt, status", [
    ("inclusive", "300", "compliant"),
    ("exclusive", "300", "non_compliant"),
    ("exclusive", "299.9", "compliant"),
])
def test_limit_comparison_variants_at_a_maximum(comparison, debt, status):
    result = screen(Stub(interest_bearing_debt=Decimal(debt)), rulings={"limit_comparison": comparison})
    assert result.status == status


@pytest.mark.parametrize("comparison, status", [("inclusive", "compliant"), ("exclusive", "non_compliant")])
def test_limit_comparison_variants_at_a_minimum(comparison, status):
    result = screen(Stub(tangible_assets=Decimal("300")), rulings={"limit_comparison": comparison})
    assert result.status == status


# A depressed share price: debt is 20% of total assets but twice the market cap.
DEPRESSED = dict(interest_bearing_debt=Decimal("200"), interest_bearing_deposits=Decimal("10"), market_cap=Decimal("100"))


@pytest.mark.parametrize("basis, status", [
    ("both_must_pass", "non_compliant"),
    ("market_cap_only", "non_compliant"),
    ("total_assets_only", "compliant"),
])
def test_headline_basis_variants(basis, status):
    result = screen(Stub(**DEPRESSED), rulings={"headline_basis": basis})
    assert (result.headline_basis, result.status) == (basis, status)
    # Both methods are still computed and reported.
    assert result.methodologies["market_cap_method"]["status"] == "non_compliant"
    assert result.methodologies["total_assets_method"]["status"] == "compliant"


def test_total_assets_only_ignores_an_unknown_market_cap_and_drops_its_citation():
    result = screen(Stub(market_cap=None), rulings={"headline_basis": "total_assets_only"})
    assert result.status == "compliant"
    assert {s["method"] for s in result.screens.values()} == {"total_assets_method"}
    assert "AAOIFI §3/4/2, §3/4/3 (market capitalisation)" not in result.citations
    assert "Methodologies (total_assets_method decides)" in result.report


def test_market_cap_only_ignores_a_failing_book_method():
    result = screen(Stub(interest_bearing_deposits=Decimal("400"), market_cap=Decimal("10000")),
                    rulings={"headline_basis": "market_cap_only"})
    assert result.status == "compliant"
    assert "Failed by" not in result.report


def test_statement_age_variant_limits_the_age():
    assert screen(Stub(balance_sheet_date=date(2025, 6, 18))).status == "compliant"
    result = screen(Stub(balance_sheet_date=date(2025, 6, 17)))
    assert (result.status, result.reason_codes) == ("insufficient_data", ["stale_financials"])
    assert result.data_period["max_age_months"] == 18


def test_unknown_data_variant_keeps_an_unknown_input_unknown():
    result = screen(Stub(non_permissible_income=None))
    assert result.rulings["unknown_data"]["variant"] == "unknown_is_not_zero"
    assert result.status == "insufficient_data"
    with pytest.raises(UpstreamDataError):
        ScreenEngine(Stub(non_permissible_income=None), today=TODAY).screen("T")


A, B = "us-gaap:CommonClassAMember", "us-gaap:CommonClassBMember"
# 10 Class A shares, each with the rights of 9 Class B shares, and 10 Class B: 100 B-equivalents.
CLASSES = [ShareClass(A, Decimal("10"), Decimal("9")), ShareClass(B, Decimal("10"), Decimal("1"))]


@pytest.mark.parametrize("basis, per_share, investor", [
    ("equal_weight", Decimal("0.5000"), Decimal("5.0000")),  # 10 / 20 shares
    ("normalized", Decimal("0.1000"), Decimal("1.0000")),  # 10 / 100 B-equivalents, weight 1
])
def test_purification_share_basis_variants(basis, per_share, investor):
    stub = Stub(outstanding_shares=Decimal("20"),
                share_classes=ShareClasses(CLASSES, Decimal("100"), B, Decimal("1")))
    result = screen(stub, rulings={"purification_share_basis": basis})
    assert (result.wash_amount_per_share, result.investor_wash_amount) == (per_share, investor)
    # Both bases are reported whichever is the headline.
    assert result.share_count_methods["equal_weight"]["wash_amount_per_share"] == Decimal("0.5000")
    assert result.share_count_methods["normalized"]["wash_amount_per_share"] == Decimal("0.1000")


def test_normalized_basis_without_class_weights_gives_no_amount():
    result = screen(rulings={"purification_share_basis": "normalized"})
    assert result.status == "compliant"
    assert result.purification["status"] == "unknown"
    assert "normalized share count unknown" in result.purification["reason"]
    assert result.wash_amount_per_share is None and result.investor_wash_amount is None


def test_revenue_plus_interest_adds_interest_income_to_the_denominator():
    stub = Stub(non_permissible_income=Decimal("55"), interest_income_outside_revenue=Decimal("100"))
    assert screen(stub).screens["non_permissible_income"]["status"] == "fail"  # 55 / 1000
    result = screen(stub, rulings={"npi_denominator": "revenue_plus_interest"})
    assert result.screens["non_permissible_income"]["status"] == "pass"  # 55 / 1100 is exactly 5%
    assert result.ratios["non_permissible_income_pct"] == Decimal("5.00")
    assert "total_income = revenue 1000 + interest income 100 (npi_denominator=revenue_plus_interest)" in (
        result.estimation_notes
    )


def test_revenue_plus_interest_without_the_interest_figure_is_unknown_not_revenue_alone():
    stub = Stub(interest_income_outside_revenue=None,
                unknown_reasons={"interest_income_outside_revenue": "the SEC filing reports no interest income"})
    result = screen(stub, rulings={"npi_denominator": "revenue_plus_interest"})
    assert result.status == "insufficient_data"
    assert result.missing_inputs == ["total_income"]
    assert result.unknown_inputs[0]["reason"] == (
        "npi_denominator=revenue_plus_interest needs interest income outside revenue: "
        "the SEC filing reports no interest income"
    )
