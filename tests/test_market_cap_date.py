"""market_cap_date: market cap on the balance-sheet date or averaged, from recorded Yahoo and SEC data."""
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from conftest import SCREENING_DATE
from recorded import FIXTURES, RecordedTicker, load, patch_network
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener import market_cap_history as history
from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.rulings import load_rulebook


class HistoryTicker(RecordedTicker):
    def history(self, start, end, **kwargs):
        assert kwargs["auto_adjust"] is False
        path = FIXTURES / f"yahoo_history_{self.symbol}.json"
        recorded = load(path.name) if path.exists() else {"closes": {}, "splits": []}
        splits = dict(recorded["splits"])
        days = [d for d in recorded["closes"] if start <= d < end]
        return pd.DataFrame(
            {"Close": [float(recorded["closes"][d]) for d in days],
             "Stock Splits": [float(splits.get(d, 0)) for d in days]},
            index=pd.to_datetime(days).tz_localize("America/New_York"),
        )

    def __init__(self, symbol):
        super().__init__(symbol)
        self.symbol = symbol.lower()


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    monkeypatch.setattr(yfinance_source.yf, "Ticker", HistoryTicker)
    plain = SecXbrlSource.get_company_facts

    def with_share_history(self, ticker):
        payload = plain(self, ticker)
        path = FIXTURES / f"sec_share_history_{ticker.lower()}.json"
        if path.exists():
            for taxonomy, tags in load(path.name)["facts"].items():
                payload["facts"].setdefault(taxonomy, {}).update(tags)
        return payload

    monkeypatch.setattr(SecXbrlSource, "get_company_facts", with_share_history)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


def screen(provider, ticker, variant, profile=None, **kwargs):
    return ScreenEngine(provider, profile=profile, rulings={"market_cap_date": variant}).screen(ticker, **kwargs)


def nvda_close(day):
    return Decimal(load("yahoo_history_nvda.json")["closes"][day])


def test_statement_date_is_the_close_times_the_count_on_or_before_the_balance_sheet_date(unified):
    result = screen(unified, "NVDA", "statement_date")
    basis = result.market_cap_basis
    assert basis["date"] == date(2026, 10, 25)
    # A Sunday: the last close is Friday's.
    assert basis["price"]["date"] == date(2026, 10, 23)
    assert basis["shares"]["as_of"] == date(2026, 8, 21)
    assert basis["value"] == (nvda_close("2026-10-23") * 24100000000).quantize(Decimal("1"))
    debt = unified.get_financials("NVDA").interest_bearing_debt
    assert result.methodologies["market_cap_method"]["ratios"]["debt_to_market_cap"] == (
        debt / basis["value"]).quantize(Decimal("0.0001"))
    assert "Market cap (statement_date)" in result.report
    assert not any(n.startswith("market cap is current") for n in result.estimation_notes)


def test_a_pre_split_count_meets_a_split_adjusted_close_on_one_basis():
    # NVDA 10-for-1, ex-date 2024-06-10. The 10-K cover count of 2024-02-16 is on the old
    # basis; Yahoo's close of 2024-04-26 is restated to the new one, so the count is moved too.
    recorded = load("yahoo_history_nvda.json")
    closes = {date.fromisoformat(d): Decimal(c) for d, c in recorded["closes"].items()}
    splits = [history.Split(date.fromisoformat(d), Decimal(r)) for d, r in recorded["splits"]]
    counts = history.unambiguous_counts(history.sec_share_counts(load("sec_share_history_nvda.json")), splits)
    cap = history.on_date(date(2024, 4, 28), closes, counts, splits)
    assert (cap["shares"]["as_of"], cap["shares"]["shares"]) == (date(2024, 2, 16), Decimal("2500000000"))
    assert cap["shares"]["split_factor_to_today"] == 10
    actual_close = nvda_close("2024-04-26") * 10
    assert cap["value"] == (actual_close * 2500000000).quantize(Decimal("1"))


def test_a_count_restated_by_a_later_filing_is_not_used():
    counts = history.sec_share_counts(load("sec_share_history_nvda.json"))
    on_jan_28 = [c for c in counts if c.day == date(2024, 1, 28)]
    # The FY2025 10-K restates 2024-01-28 as 24,643,000,000 (post-split); the FY2024 10-K said 2,464,000,000.
    assert [(c.shares, c.filed) for c in on_jan_28] == [(Decimal("2464000000"), date(2024, 2, 21))]


def test_a_count_with_a_split_between_its_date_and_its_filing_is_dropped():
    split = [history.Split(date(2024, 6, 10), Decimal("10"))]
    straddles = history.ShareCount(date(2024, 5, 31), Decimal("1"), date(2024, 6, 20), "x")
    before = history.ShareCount(date(2024, 5, 24), Decimal("1"), date(2024, 5, 29), "x")
    assert history.unambiguous_counts([straddles, before], split) == [before]


def test_msci_m_averages_36_month_ends_across_the_split(unified):
    result = ScreenEngine(unified, profile="msci_m").screen("NVDA")
    basis = result.market_cap_basis
    assert basis["method"] == "average_36m_month_end"
    assert basis["window"]["points"] == 36
    assert (basis["window"]["first"], basis["window"]["last"]) == (date(2023, 12, 29), date(2026, 11, 30))
    assert basis["splits"] == [{"ex_date": date(2024, 6, 10), "ratio": Decimal("10.0")}]
    assert Decimal("1.5E12") < basis["value"] < Decimal("6E12")
    assert result.rulings["market_cap_date"]["citations"][0].startswith("MSCI")


def test_pre_split_month_ends_use_ten_times_the_close_with_the_old_basis_count():
    recorded = load("yahoo_history_nvda.json")
    closes = {date.fromisoformat(d): Decimal(c) for d, c in recorded["closes"].items()}
    splits = [history.Split(date.fromisoformat(d), Decimal(r)) for d, r in recorded["splits"]]
    counts = history.unambiguous_counts(history.sec_share_counts(load("sec_share_history_nvda.json")), splits)
    basis = history.month_end_average(date(2024, 3, 15), 2, closes, counts, splits)
    # January's count is the 2024-01-28 balance sheet, February's the 2024-02-16 cover page.
    expected = (nvda_close("2024-01-31") * 10 * 2464000000 + nvda_close("2024-02-29") * 10 * 2500000000) / 2
    assert basis["value"] == expected.quantize(Decimal("1"))


def test_ftse_ir_daily_average_over_the_prior_24_months(unified):
    basis = screen(unified, "AAPL", "average_24m_daily").market_cap_basis
    window = basis["window"]
    assert window["frequency"] == "daily"
    assert window["start"] == date(2024, 12, 17)
    assert window["last"] == date(2026, 12, 16)  # the screening day's close is not in the window
    closes = load("yahoo_history_aapl.json")["closes"]
    assert window["points"] == sum(1 for d in closes if "2024-12-17" <= d < SCREENING_DATE.isoformat())
