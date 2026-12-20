from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Callable, Optional

import yfinance as yf

from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.market_cap_history import Split


def _finite_decimal(value) -> Optional[Decimal]:
    # yfinance reports gaps as NaN; Decimal('NaN') is truthy and breaks comparisons, so it is missing.
    if value is None:
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return number if number.is_finite() else None


def _fetch(ticker: str, what: str, getter: Callable):
    # yfinance raises many unrelated types (HTTP, rate limit, KeyError, ValueError) for one failure.
    try:
        return getter()
    except Exception as exc:
        raise UpstreamDataError(f"yfinance {what} lookup failed for {ticker.upper()}: {exc}") from exc


class YFinanceSource:
    def _info(self, ticker: str) -> dict:
        return _fetch(ticker, "info", lambda: yf.Ticker(ticker).info) or {}

    def get_profile(self, ticker: str) -> dict:
        info = self._info(ticker)
        # Some quotes carry only the display name or the key ("resorts-casinos") of the industry.
        field = next((f for f in ("industry", "industryDisp", "industryKey") if info.get(f)), "")
        return {
            "name": info.get("shortName") or info.get("longName") or "",
            "sector": info.get("sector") or "",
            "industry": info[field] if field else "",
            "industry_field": field,
            "business_summary": info.get("longBusinessSummary") or "",
        }

    def get_market_data(self, ticker: str) -> dict:
        info = self._info(ticker)
        # sharesOutstanding counts one class for dual-class issuers (GHC, GOOGL); the implied
        # count (market cap / price) covers every class, which the per-share wash divides by.
        shares = _finite_decimal(info.get("impliedSharesOutstanding")) or _finite_decimal(
            info.get("sharesOutstanding")
        )
        return {
            "market_cap": _finite_decimal(info.get("marketCap")),
            "shares_outstanding": shares,
        }

    def get_financials(self, ticker: str) -> dict:
        def statements():
            t = yf.Ticker(ticker)
            return t.balance_sheet, t.financials

        balance_sheet, income_stmt = _fetch(ticker, "statements", statements)

        def _latest_value(df, key: str) -> Optional[Decimal]:
            if df is None or df.empty or key not in df.index:
                return None
            return _finite_decimal(df.loc[key].iloc[0])

        total_assets = _latest_value(balance_sheet, "Total Assets")
        # Owner ruling 2026-12-17: real assets only, never "Net Tangible Assets" (equity less
        # intangibles). Net PPE may already hold lease ROU assets, so no lease row is added.
        net_ppe = _latest_value(balance_sheet, "Net PPE")
        inventory = _latest_value(balance_sheet, "Inventory")
        if net_ppe is None:
            tangible_assets = None
            tangible_notes = ["tangible_assets unknown: Yahoo Finance has no Net PPE"]
        elif inventory is None:
            tangible_assets = net_ppe
            tangible_notes = [f"tangible_assets = real assets only: Yahoo Net PPE {net_ppe}",
                              "tangible_assets: no inventory reported, counted as none"]
        else:
            tangible_assets = net_ppe + inventory
            tangible_notes = [f"tangible_assets = real assets only: Yahoo Net PPE {net_ppe} + Inventory {inventory}"]
        cash_equivalents = _latest_value(balance_sheet, "Cash And Cash Equivalents") or _latest_value(
            balance_sheet, "Cash And Cash Equivalents At Carrying Value"
        )

        def _first_reported(df, *keys: str) -> Optional[Decimal]:
            # A reported 0 is a real value, so only a missing row falls through to the next name.
            for key in keys:
                value = _latest_value(df, key)
                if value is not None:
                    return value
            return None

        # yfinance 1.x has no "Total Revenue" row; its revenue row is "Operating Revenue".
        total_income = _first_reported(income_stmt, "Total Revenue", "TotalRevenue", "Operating Revenue")

        # Current yfinance names the short-term row "Current Debt"; the other two are older names.
        short_term_debt = _first_reported(balance_sheet, "Current Debt", "Short Long Term Debt", "Short Term Debt")
        long_term_debt = _first_reported(balance_sheet, "Long Term Debt", "Long Term Debt And Capital Lease Obligation")
        # A missing part is unknown, not zero: summing only one part would understate debt.
        interest_bearing_debt = None
        if short_term_debt is not None and long_term_debt is not None:
            interest_bearing_debt = short_term_debt + long_term_debt

        def _latest_date(df) -> Optional[str]:
            # Columns are statement dates, newest first; _latest_value reads the first.
            if df is None or df.empty:
                return None
            return str(df.columns[0])[:10]

        return {
            "balance_sheet_date": _latest_date(balance_sheet),
            "income_period_end": _latest_date(income_stmt),
            "total_income": total_income,
            "total_assets": total_assets,
            "tangible_assets": tangible_assets,
            "tangible_assets_notes": tangible_notes,
            "cash_equivalents": cash_equivalents,
            "interest_bearing_debt": interest_bearing_debt,
        }

    def get_price_history(self, ticker: str, start: date, end: date) -> tuple[dict, list]:
        """Daily closes from start to end (both included) and the splits in that range.

        auto_adjust=False: Close is restated for splits but not for dividends ("Adj Close" is).
        """
        frame = _fetch(ticker, "price history", lambda: yf.Ticker(ticker).history(
            start=start.isoformat(), end=(end + timedelta(days=1)).isoformat(),
            interval="1d", auto_adjust=False, actions=True))
        closes, splits = {}, []
        if frame is None or frame.empty:
            return closes, splits
        for stamp, row in frame.iterrows():
            day = stamp.date()
            close = _finite_decimal(row.get("Close"))
            if close is not None and close > 0:
                closes[day] = close
            ratio = _finite_decimal(row.get("Stock Splits"))
            if ratio:
                splits.append(Split(day, ratio))
        return closes, splits
