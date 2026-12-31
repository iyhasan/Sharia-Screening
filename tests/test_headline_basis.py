"""Owner ruling 2026-12-17: a stock is compliant only if both methods are compliant."""
from datetime import date
from decimal import Decimal

from sharia_screener import ScreenEngine
from sharia_screener.models import CompanyProfile, Financials
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap

CLEAN = {
    "market_cap": Decimal("1000"),
    "interest_bearing_debt": Decimal("100"),
    "interest_bearing_deposits": Decimal("100"),
    "total_income": Decimal("1000"),
    "non_permissible_income": Decimal("10"),
    "total_assets": Decimal("1000"),
    "tangible_assets": Decimal("500"),
    "outstanding_shares": Decimal("100"),
    "deposit_components": {"interest_bearing_securities": Decimal("0")},
    "debt_components": {"finance_leases": Decimal("0")},
}


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, **overrides):
        self.figures = {**CLEAN, **overrides}

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Clean Co", sector="Technology", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return Financials(**self.figures, as_of="2026-09-30", balance_sheet_date=date(2026, 9, 30))


def screen(**overrides):
    return ScreenEngine(Stub(**overrides)).screen("T", shares_held=Decimal("10"), fail_on_insufficient_data=False)


def method_statuses(result):
    return {name: m["status"] for name, m in result.methodologies.items()}


def test_book_passes_market_cap_fails_is_non_compliant():
    # A depressed share price: debt is 20% of total assets but twice the market cap.
    result = screen(interest_bearing_debt=Decimal("200"), interest_bearing_deposits=Decimal("10"), market_cap=Decimal("100"))

    assert method_statuses(result) == {"total_assets_method": "compliant", "market_cap_method": "non_compliant"}
    assert (result.status, result.compliant) == ("non_compliant", False)
    assert result.reason_codes == ["debt_ratio_exceeded"]
    assert result.screens["debt"]["status"] == "fail"
    assert result.screens["debt"]["method"] == "market_cap_method"
    assert result.purification["status"] == "not_applicable"
    assert result.wash_amount_per_share is None and result.investor_wash_amount is None
    assert "Failed by: market_cap_method (debt_ratio_exceeded)." in result.report
    assert "AAOIFI §3/4/2, §3/4/3 (market capitalisation)" in result.citations


def test_market_cap_passes_book_fails_is_non_compliant():
    result = screen(interest_bearing_deposits=Decimal("400"), market_cap=Decimal("10000"))

    assert method_statuses(result) == {"total_assets_method": "non_compliant", "market_cap_method": "compliant"}
    assert result.status == "non_compliant"
    assert result.reason_codes == ["deposit_ratio_exceeded"]
    assert result.screens["deposits"]["method"] == "total_assets_method"
    assert "Failed by: total_assets_method (deposit_ratio_exceeded)." in result.report


def test_codes_from_both_failed_methods_are_listed_once():
    result = screen(interest_bearing_debt=Decimal("400"), market_cap=Decimal("200"))

    assert method_statuses(result) == {"total_assets_method": "non_compliant", "market_cap_method": "non_compliant"}
    assert result.reason_codes == ["debt_ratio_exceeded", "deposit_ratio_exceeded"]


def test_market_cap_unknown_with_book_compliant_is_insufficient_data():
    result = screen(market_cap=None)

    assert method_statuses(result) == {"total_assets_method": "compliant", "market_cap_method": "insufficient_data"}
    assert (result.status, result.compliant) == ("insufficient_data", False)
    assert result.reason_codes == ["missing_required_data"]
    assert result.screens["debt"]["status"] == "unknown"
    assert result.purification["status"] == "unknown"
    assert result.wash_amount_per_share is None


def test_a_failed_method_outweighs_an_unknown_one():
    result = screen(market_cap=None, interest_bearing_debt=Decimal("400"))

    assert method_statuses(result) == {"total_assets_method": "non_compliant", "market_cap_method": "insufficient_data"}
    assert result.status == "non_compliant"
    assert result.reason_codes == ["debt_ratio_exceeded"]


def test_purification_only_when_both_methods_pass():
    result = screen()

    assert result.status == "compliant" and result.headline_basis == "both_must_pass"
    assert result.purification["status"] == "computed"
    assert result.wash_amount_per_share == Decimal("0.1000")
    assert result.investor_wash_amount == Decimal("1.0000")
    assert "Methodologies (both must pass): total_assets_method=compliant, market_cap_method=compliant." in result.report

