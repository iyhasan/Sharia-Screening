"""Serve one foreign filer's recorded SEC and Yahoo answers (tests/fixtures/foreign/<ticker>/)."""
import json
from pathlib import Path

import pandas as pd

from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FIXTURES = Path(__file__).parent / "fixtures" / "foreign"


def patch_network(monkeypatch, ticker):
    """Serves the recording and returns its Yahoo part, which a test may change."""
    folder = FIXTURES / ticker.lower()
    manifest = json.loads((folder / "manifest.json").read_text())
    yahoo = json.loads((folder / "yahoo.json").read_text())

    class Ticker:
        def __init__(self, symbol):
            self.symbol, self.info = symbol, yahoo["info"]

        def history(self, start, end, **kwargs):
            assert kwargs["auto_adjust"] is False
            recorded = yahoo["histories"].get(self.symbol, {"closes": {}, "splits": []})
            splits = dict(recorded["splits"])
            days = [d for d in sorted({*recorded["closes"], *splits}) if start <= d < end]
            return pd.DataFrame(
                {"Close": [float(recorded["closes"].get(d, "nan")) for d in days],
                 "Stock Splits": [float(splits.get(d, 0)) for d in days]},
                index=pd.to_datetime(days).tz_localize("America/New_York"))

    monkeypatch.setattr(SecXbrlSource, "_fetch_text", lambda self, url: (folder / manifest[url]).read_text())
    monkeypatch.setattr(yfinance_source.yf, "Ticker", Ticker)
    return yahoo
