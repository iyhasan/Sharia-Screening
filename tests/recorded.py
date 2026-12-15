"""Serve the recorded SEC and Yahoo payloads in tests/fixtures/ at the network boundary."""
import json
from pathlib import Path

import pandas as pd

from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


def sec_fetch_json(url):
    if url == SecXbrlSource.TICKER_MAP_URL:
        return load("sec_company_tickers.json")
    for entry in load("sec_company_tickers.json").values():
        cik = str(entry["cik_str"]).zfill(10)
        name = entry["ticker"].lower()
        if url == SecXbrlSource.FACTS_URL.format(cik=cik):
            return load(f"sec_companyfacts_{name}.json")
        if url == SecXbrlSource.SUBMISSIONS_URL.format(cik=cik):
            return load(f"sec_submissions_{name}.json")
    raise AssertionError(f"no recording for SEC request: {url}")


def _frame(recorded):
    rows = recorded["rows"]
    return pd.DataFrame(
        [[float("nan") if v is None else v for v in values] for values in rows.values()],
        index=list(rows),
        columns=pd.to_datetime(recorded["columns"]),
    )


class RecordedTicker:
    def __init__(self, symbol):
        recorded = load(f"yahoo_{symbol.lower()}.json")
        self.info = recorded["info"]
        self.balance_sheet = _frame(recorded["balance_sheet"])
        self.financials = _frame(recorded["financials"])


def patch_network(monkeypatch):
    monkeypatch.setattr(SecXbrlSource, "_fetch_json", lambda self, url: sec_fetch_json(url))

    def no_text(self, url):
        raise AssertionError(f"no recording for SEC request: {url}")

    monkeypatch.setattr(SecXbrlSource, "_fetch_text", no_text)
    monkeypatch.setattr(yfinance_source.yf, "Ticker", RecordedTicker)
