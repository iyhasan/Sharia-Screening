"""YFinanceSource on Yahoo data recorded 2026-12-15 with yfinance 1.8.0 (see tests/fixtures/README.md)."""
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener.datasources.yfinance_source import YFinanceSource

M = Decimal("1000000")

# Latest annual column of each recorded balance sheet, in $m; tangible assets are Net PPE + Inventory.
EXPECTED = {
    "AAPL": dict(total_assets=404548 * M, tangible_assets=(52084 + 14541) * M, cash_equivalents=36305 * M,
                 interest_bearing_debt=(11903 + 68208) * M),
    "MSFT": dict(total_assets=758376 * M, tangible_assets=(337253 + 1397) * M, cash_equivalents=20935 * M,
                 interest_bearing_debt=(9227 + 31067) * M),
    "NVDA": dict(total_assets=206803 * M, tangible_assets=(13250 + 21403) * M, cash_equivalents=10605 * M,
                 interest_bearing_debt=(999 + 7469) * M),
    "GHC": dict(total_assets=Decimal("8395713000"), tangible_assets=Decimal("992252000") + Decimal("303370000"),
                cash_equivalents=Decimal("266988000"),
                interest_bearing_debt=Decimal("175138000") + Decimal("705618000")),
}


@pytest.fixture
def yahoo(monkeypatch):
    patch_network(monkeypatch)
    return YFinanceSource()


@pytest.mark.parametrize("ticker", sorted(EXPECTED))
def test_recorded_balance_sheet(yahoo, ticker):
    fin = yahoo.get_financials(ticker)
    assert {k: fin[k] for k in EXPECTED[ticker]} == EXPECTED[ticker]


@pytest.mark.parametrize("ticker", sorted(EXPECTED))
def test_debt_is_current_debt_plus_long_term_debt(yahoo, ticker):
    # Not "Long Term Debt And Capital Lease Obligation", which yfinance also reports and is larger for MSFT, NVDA, GHC.
    assert yahoo.get_financials(ticker)["interest_bearing_debt"] == EXPECTED[ticker]["interest_bearing_debt"]


REVENUE = {"AAPL": Decimal("478834000000"), "MSFT": Decimal("331839000000"),
           "NVDA": Decimal("215938000000"), "GHC": Decimal("4911563000")}


@pytest.mark.parametrize("ticker", sorted(EXPECTED))
def test_total_income_is_the_operating_revenue_row(yahoo, ticker):
    # yfinance 1.8.0 has no "Total Revenue" row; AAPL's figure equals its SEC revenue.
    assert yahoo.get_financials(ticker)["total_income"] == REVENUE[ticker]


@pytest.mark.parametrize("ticker, market_cap, shares, sector, industry", [
    ("AAPL", Decimal("4834421374976"), Decimal("14532182000"), "Technology", "Consumer Electronics"),
    ("MSFT", Decimal("3179822186496"), Decimal("7426194552"), "Technology", "Software - Infrastructure"),
    ("NVDA", Decimal("2966879993856"), Decimal("24000000000"), "Technology", "Semiconductors"),
    # GHC's sharesOutstanding (3,204,785) counts Class B only; the implied count covers both classes.
    ("GHC", Decimal("4992746496"), Decimal("4168786"), "Industrials", "Conglomerates"),
])
def test_recorded_info(yahoo, ticker, market_cap, shares, sector, industry):
    assert yahoo.get_market_data(ticker) == {"market_cap": market_cap, "shares_outstanding": shares}
    profile = yahoo.get_profile(ticker)
    assert (profile["sector"], profile["industry"]) == (sector, industry)


@pytest.mark.parametrize("ticker, statement_date", [
    ("AAPL", "2026-09-30"), ("MSFT", "2026-06-30"), ("NVDA", "2026-01-31"), ("GHC", "2025-12-31"),
])
def test_statement_dates_are_the_latest_columns(yahoo, ticker, statement_date):
    fin = yahoo.get_financials(ticker)
    assert (fin["balance_sheet_date"], fin["income_period_end"]) == (statement_date, statement_date)
