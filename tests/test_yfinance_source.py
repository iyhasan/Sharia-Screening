import math
from decimal import Decimal

import pandas as pd
import pytest

from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.yfinance_source import YFinanceSource
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.providers.unified_provider import UnifiedProvider


def _frame(rows: dict) -> pd.DataFrame:
    return pd.DataFrame({"2025-12-31": rows})


class FakeTicker:
    def __init__(self, balance_sheet=None, financials=None, info=None, info_error=None):
        self.balance_sheet = balance_sheet if balance_sheet is not None else pd.DataFrame()
        self.financials = financials if financials is not None else pd.DataFrame()
        self._info = info or {}
        self._info_error = info_error

    @property
    def info(self):
        if self._info_error:
            raise self._info_error
        return self._info


def _patch(monkeypatch, ticker):
    monkeypatch.setattr(yfinance_source.yf, "Ticker", lambda symbol: ticker)


def test_nan_rows_become_missing(monkeypatch):
    nan = float("nan")
    _patch(monkeypatch, FakeTicker(
        balance_sheet=_frame({"Total Assets": nan, "Net Tangible Assets": math.inf,
                              "Long Term Debt": nan}),
        financials=_frame({"Total Revenue": nan, "TotalRevenue": 100.0}),
    ))
    fin = YFinanceSource().get_financials("abc")
    assert fin["total_assets"] is None
    assert fin["tangible_assets"] is None
    assert fin["interest_bearing_debt"] is None
    assert fin["total_income"] == Decimal("100.0")


def test_nan_market_data_becomes_missing(monkeypatch):
    _patch(monkeypatch, FakeTicker(info={"marketCap": float("nan"), "sharesOutstanding": 5}))
    market = YFinanceSource().get_market_data("abc")
    assert market["market_cap"] is None
    assert market["shares_outstanding"] == Decimal("5")


@pytest.mark.parametrize("info, shares", [
    # A dual-class issuer: sharesOutstanding is one class, the implied count is all of them.
    ({"sharesOutstanding": 3204785, "impliedSharesOutstanding": 4168786}, Decimal("4168786")),
    ({"sharesOutstanding": 3204785, "impliedSharesOutstanding": 0}, Decimal("3204785")),
    ({"sharesOutstanding": 3204785}, Decimal("3204785")),
])
def test_shares_cover_every_share_class(monkeypatch, info, shares):
    _patch(monkeypatch, FakeTicker(info=info))
    assert YFinanceSource().get_market_data("abc")["shares_outstanding"] == shares


@pytest.mark.parametrize("rows, revenue", [
    ({"Operating Revenue": 90.0}, Decimal("90.0")),
    ({"Total Revenue": 100.0, "Operating Revenue": 90.0}, Decimal("100.0")),
    ({"Total Revenue": 0.0, "Operating Revenue": 90.0}, Decimal("0.0")),
])
def test_total_income_rows(monkeypatch, rows, revenue):
    _patch(monkeypatch, FakeTicker(financials=_frame(rows)))
    assert YFinanceSource().get_financials("abc")["total_income"] == revenue


@pytest.mark.parametrize("error", [KeyError("marketCap"), ConnectionError("reset"),
                                   RuntimeError("Too Many Requests")])
def test_info_errors_become_upstream_errors(monkeypatch, error):
    _patch(monkeypatch, FakeTicker(info_error=error))
    source = YFinanceSource()
    for call in (source.get_market_data, source.get_profile):
        with pytest.raises(UpstreamDataError, match="ABC"):
            call("abc")


def test_statement_errors_become_upstream_errors(monkeypatch):
    def boom(symbol):
        raise ValueError("bad ticker")

    monkeypatch.setattr(yfinance_source.yf, "Ticker", boom)
    with pytest.raises(UpstreamDataError, match="ABC"):
        YFinanceSource().get_financials("abc")


def test_nan_never_reaches_financials(monkeypatch):
    _patch(monkeypatch, FakeTicker(
        balance_sheet=_frame({"Total Assets": float("nan"), "Net Tangible Assets": 50.0,
                              "Long Term Debt": 10.0, "Cash And Cash Equivalents": 5.0}),
        financials=_frame({"Total Revenue": 200.0}),
        info={"marketCap": 1000, "sharesOutstanding": 10, "longBusinessSummary": "software"},
    ))
    provider = UnifiedProvider(sec_user_agent="test test@example.com")
    monkeypatch.setattr(provider.sec, "get_financials", lambda t: {"as_of": "2025-12-31"})
    monkeypatch.setattr(provider.sec, "get_revenue_segments", lambda t: [])
    monkeypatch.setattr(provider.filings, "latest_annual_filing", lambda t: None)
    with pytest.raises(UpstreamDataError, match="total_assets"):
        provider.get_financials("abc")


def _debt(monkeypatch, rows: dict):
    _patch(monkeypatch, FakeTicker(balance_sheet=_frame(rows)))
    return YFinanceSource().get_financials("abc")["interest_bearing_debt"]


def test_debt_adds_current_debt_row(monkeypatch):
    # Row names as current yfinance reports them (MSFT, FY 2026, in $m).
    assert _debt(monkeypatch, {"Current Debt": 9227.0, "Long Term Debt": 31067.0}) == Decimal("40294.0")


def test_debt_with_one_part_missing_is_missing(monkeypatch):
    assert _debt(monkeypatch, {"Long Term Debt": 31067.0}) is None
    assert _debt(monkeypatch, {"Current Debt": 9227.0}) is None


def test_reported_zero_debt_part_is_kept(monkeypatch):
    rows = {"Current Debt": 0.0, "Short Term Debt": 50.0, "Long Term Debt": 100.0}
    assert _debt(monkeypatch, rows) == Decimal("100.0")
