"""SecXbrlSource on SEC payloads recorded 2026-12-15 (see tests/fixtures/README.md)."""
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

M = Decimal("1000000")

# Figures in $m as SEC reported them at the balance-sheet date in `as_of`.
EXPECTED = {
    "AAPL": dict(
        total_income=478834 * M, total_assets=404548 * M, interest_bearing_debt=80111 * M,
        cash_equivalents=36305 * M, shares_outstanding=Decimal("14532182000"),
        as_of="balance sheet 2026-09-26; income FY 2025-09-28 to 2026-09-26",
        balance_sheet_date="2026-09-26", income_period_end="2026-09-26",
    ),
    "MSFT": dict(
        total_income=331839 * M, total_assets=779403 * M, interest_bearing_debt=35481 * M,
        cash_equivalents=20281 * M, shares_outstanding=Decimal("7426194552"),
        as_of="balance sheet 2026-09-30; income FY 2025-07-01 to 2026-06-30",
        balance_sheet_date="2026-09-30", income_period_end="2026-06-30",
    ),
    "NVDA": dict(
        total_income=215938 * M, total_assets=372188 * M, interest_bearing_debt=32371 * M,
        cash_equivalents=29089 * M, shares_outstanding=Decimal("24000000000"),
        as_of="balance sheet 2026-10-25; income FY 2025-01-27 to 2026-01-25",
        balance_sheet_date="2026-10-25", income_period_end="2026-01-25",
    ),
    "GHC": dict(
        total_income=Decimal("4911563000"), total_assets=Decimal("8289999000"),
        interest_bearing_debt=Decimal("853434000"), cash_equivalents=Decimal("154326000"),
        shares_outstanding=None,
        as_of="balance sheet 2026-09-30; income FY 2025-01-01 to 2025-12-31",
        balance_sheet_date="2026-09-30", income_period_end="2025-12-31",
    ),
}


@pytest.fixture
def sec(monkeypatch):
    patch_network(monkeypatch)
    return SecXbrlSource(user_agent="sharia-screener tests")


@pytest.mark.parametrize("ticker", sorted(EXPECTED))
def test_recorded_financials(sec, ticker):
    fin = sec.get_financials(ticker)
    assert {k: fin[k] for k in EXPECTED[ticker]} == EXPECTED[ticker]


@pytest.mark.parametrize("ticker, status, value, tag", [
    # AAPL last tagged InvestmentIncomeInterestAndDividend for FY2023: another period, not read.
    ("AAPL", "not_reported", None, None),
    ("MSFT", "not_reported", None, None),
    ("NVDA", "reported", 2300 * M, "InvestmentIncomeInterest"),
    ("GHC", "reported", Decimal("8257000"), "InvestmentIncomeInterest"),
    ("GOOGL", "reported", 4337 * M, "InterestIncomeOther"),
])
def test_recorded_interest_income(sec, ticker, status, value, tag):
    detail = sec.get_financials(ticker)["interest_income_detail"]
    assert (detail["status"], detail["value"], detail["tag"]) == (status, value, tag)


def test_msft_investment_income_net_is_recorded_as_a_rough_upper_bound(sec):
    # MSFT's "interest and dividends income" line, net of investment expense.
    detail = sec.get_financials("MSFT")["interest_income_detail"]
    assert detail["upper_bound"] == {"tag": "InvestmentIncomeNet", "value": 3301 * M, "strict": False}


def test_nvda_debt_current_of_zero_is_added_to_noncurrent(sec):
    # NVDA 2026-10-25: DebtCurrent 0 and LongTermDebtNoncurrent 32,371m (new notes issued mid-2026).
    assert sec.get_financials("NVDA")["interest_bearing_debt"] == 32371 * M


def test_ghc_debt_uses_debt_current_with_noncurrent(sec):
    # GHC 2026-09-30 tags DebtCurrent, LongTermDebt*, ShortTermBorrowings and CommercialPaper;
    # DebtCurrent already holds the short-term parts.
    assert sec.get_financials("GHC")["interest_bearing_debt"] == Decimal("853434000")


def test_ghc_dual_class_shares_are_not_in_companyfacts(sec):
    # GHC tags cover-page shares per class (A and B), which companyfacts leaves out.
    assert sec.get_financials("GHC")["shares_outstanding"] is None


@pytest.mark.parametrize("ticker, name, industry, sic, cik", [
    ("AAPL", "Apple Inc.", "Electronic Computers", "3571", "320193"),
    ("MSFT", "MICROSOFT CORP", "Services-Prepackaged Software", "7372", "789019"),
    ("NVDA", "NVIDIA CORP", "Semiconductors & Related Devices", "3674", "1045810"),
    ("GHC", "Graham Holdings Co", "Services-Educational Services", "8200", "104889"),
])
def test_recorded_profile(sec, ticker, name, industry, sic, cik):
    profile = {"name": name, "industry": industry, "sector": "", "sic": sic, "cik": cik}
    assert sec.get_profile(ticker) == profile


@pytest.mark.parametrize("ticker", sorted(EXPECTED))
def test_inline_xbrl_filings_give_no_segments(sec, ticker):
    # The latest 10-K/10-Q primary document is inline XBRL (.htm), which the segment reader skips.
    assert sec.get_revenue_segments(ticker) == []
