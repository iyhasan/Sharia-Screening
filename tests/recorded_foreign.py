"""Serve one foreign filer's recorded SEC answers, prices and rates (tests/fixtures/foreign/<ticker>/)."""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from recorded import price_history
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.providers import unified_provider

FIXTURES = Path(__file__).parent / "fixtures" / "foreign"


def patch_network(monkeypatch, ticker):
    """Serves the recording and returns its prices and rates, which a test may change."""
    folder = FIXTURES / ticker.lower()
    manifest = json.loads((folder / "manifest.json").read_text())
    given = json.loads((folder / "prices.json").read_text())

    class Prices:
        name = "recorded price history"

        def get_price_history(self, symbol, start, end):
            return price_history(given["histories"].get(symbol, {"closes": {}, "splits": []}), start, end)

    class Rates:
        name = "recorded rates"

        def per_usd(self, currency):
            return {date.fromisoformat(d): Decimal(r) for d, r in given["rates"].get(currency, {}).items()}

    monkeypatch.setattr(SecXbrlSource, "_fetch_text", lambda self, url: (folder / manifest[url]).read_text())
    monkeypatch.setattr(unified_provider, "SecPriceSource", lambda sec: Prices())
    monkeypatch.setattr(unified_provider, "FedRates", Rates)
    return given
