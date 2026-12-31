"""Debt and deposits on recorded SEC payloads: convertibles (AKAM), finance leases (WMT, MSFT),
no debt (ANET) and securities beside cash (AAPL). See tests/fixtures/README.md."""
from decimal import Decimal

import pytest

from recorded import patch_network, with_market_cap
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.models import CompanyProfile

M = Decimal("1000000")


@pytest.fixture
def sec(monkeypatch):
    patch_network(monkeypatch)
    return SecXbrlSource(user_agent="sharia-screener tests")


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


@pytest.mark.parametrize("ticker, borrowings, leases, components", [
    # Convertible notes are the only debt AKAM tags, current and non-current.
    ("AKAM", Decimal("7567687000"), 0, "ConvertibleNotesPayableCurrent 1148346000 + ConvertibleLongTermNotesPayable 6419341000"),
    # WMT shows finance leases as their own lines beside its borrowings.
    ("WMT", 57460 * M, 6832 * M, "LongTermDebtCurrent 3221000000 + LongTermDebtNoncurrent 41962000000 + "
                                  "ShortTermBorrowings 12277000000 + FinanceLeaseLiabilityCurrent 893000000"),
    ("MSFT", 35481 * M, 70973 * M, "LongTermDebt 35481000000 + FinanceLeaseLiability 70973000000"),
    ("AAPL", 80111 * M, 1456 * M, "LongTermDebt 78114000000 + FinanceLeaseLiability 1456000000"),
])
def test_debt_components(sec, ticker, borrowings, leases, components):
    fin = sec.get_financials(ticker)
    assert (fin["interest_bearing_debt"], fin["finance_leases"]) == (borrowings, leases)
    assert fin["debt_notes"][0].startswith("interest_bearing_debt = " + components)


def test_anet_reports_no_debt_and_is_screened_on_zero(unified):
    fin = unified.get_financials("ANET")
    assert fin.interest_bearing_debt == 0
    assert fin.debt_components == {"finance_leases": 0}
    assert any(n.startswith("reports no debt: no debt tag, and the liabilities add up") for n in fin.estimation_notes)


def test_aapl_securities_are_held_apart_from_cash(unified):
    fin = unified.get_financials("AAPL")
    assert fin.interest_bearing_deposits == 36305 * M
    assert fin.deposit_components == {"interest_bearing_securities": (20417 + 80213) * M}
    assert "interest-bearing securities, non-current: MarketableSecuritiesNoncurrent 80213000000" in fin.estimation_notes


def test_aapl_fails_msci_on_cash_and_securities_but_passes_on_cash_alone(unified):
    result = ScreenEngine(unified, profile="msci").screen("AAPL")
    assert result.reason_codes == ["deposit_ratio_exceeded"]
    assert result.ratios["interest_deposits_to_total_assets"] == Decimal("0.3385")
    cash_only = ScreenEngine(unified, profile="msci", rulings={"deposits_scope": "cash_and_equivalents"})
    assert cash_only.screen("AAPL", fail_on_insufficient_data=False).screens["deposits"]["status"] == "pass"


def test_msft_securities_are_unknown_beside_mixed_long_term_investments(unified):
    result = ScreenEngine(unified, profile="msci", rulings={"unclear_figures": "stay_unknown"}).screen(
        "MSFT", fail_on_insufficient_data=False)
    assert result.screens["deposits"]["status"] == "unknown"
    assert "LongTermInvestments 37808000000 may hold debt securities" in result.screens["deposits"]["reason"]


def test_msft_deposits_pass_even_if_every_long_term_investment_counts(unified):
    result = ScreenEngine(with_market_cap(unified, 3000000 * M)).screen("MSFT", fail_on_insufficient_data=False)
    known = result.screens["deposits"]["range"]
    assert result.screens["deposits"]["status"] == "pass"
    assert known["low"] < known["high"] and "LongTermInvestments 37808000000" in known["why"]
    assert {(d["check"], d["method"]) for d in result.decided_from_range if d["check"] == "deposits"} == {
        ("deposits", "total_assets_method"), ("deposits", "market_cap_method")}


def test_walmart_finance_leases_are_added_to_its_debt(unified, monkeypatch):
    # SIC 5331 is mixed, so the industry is given: this test is about the leases.
    monkeypatch.setattr(unified, "get_company_profile", lambda t: CompanyProfile(t, "Walmart Inc.", "", "Services-Prepackaged Software"))
    with_market_cap(unified, 800000 * M)
    result = ScreenEngine(unified).screen("WMT")
    without = ScreenEngine(unified, rulings={"debt_scope": "borrowings"}).screen("WMT")
    assert result.ratios["debt_to_total_assets"] > without.ratios["debt_to_total_assets"]
    assert any(n.startswith("interest_bearing_debt adds finance leases of 6832000000") for n in result.estimation_notes)
