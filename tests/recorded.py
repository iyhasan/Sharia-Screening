"""Serve the recorded SEC and Yahoo payloads in tests/fixtures/ at the network boundary."""
import json
from pathlib import Path

import pandas as pd

from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


def _filing_base(name, kind="filing"):
    index = FIXTURES / f"sec_{kind}_index_{name}.json"
    if not index.exists():
        return None
    return "https://www.sec.gov" + json.loads(index.read_text())["directory"]["name"] + "/"


def sec_fetch_json(url):
    if url == SecXbrlSource.TICKER_MAP_URL:
        return load("sec_company_tickers.json")
    for entry in load("sec_company_tickers.json").values():
        cik = str(entry["cik_str"]).zfill(10)
        name = entry["ticker"].lower()
        if url == f"{_filing_base(name)}index.json":
            return load(f"sec_filing_index_{name}.json")
        if url == f"{_filing_base(name, 'structure')}index.json":
            return load(f"sec_structure_index_{name}.json")
        if url == SecXbrlSource.FACTS_URL.format(cik=cik):
            return load(f"sec_companyfacts_{name}.json")
        if url == SecXbrlSource.SUBMISSIONS_URL.format(cik=cik):
            return load(f"sec_submissions_{name}.json")
    raise AssertionError(f"no recording for SEC request: {url}")


def sec_fetch_text(url):
    for entry in load("sec_company_tickers.json").values():
        name = entry["ticker"].lower()
        base = _filing_base(name)
        if base and url.startswith(base) and url.endswith("_htm.xml"):
            return (FIXTURES / f"sec_filing_{name}.xml").read_text()
        structure = _filing_base(name, "structure")
        if structure and url.startswith(structure) and url.endswith(("_cal.xml", ".xsd")):
            return (FIXTURES / f"sec_structure_{name}.xml").read_text()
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
        self.symbol = symbol.lower()
        recorded = load(f"yahoo_{symbol.lower()}.json")
        self.info = recorded["info"]
        self.balance_sheet = _frame(recorded["balance_sheet"])
        self.financials = _frame(recorded["financials"])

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


_company_facts = SecXbrlSource.get_company_facts


def _with_share_history(self, ticker):
    payload = _company_facts(self, ticker)
    path = FIXTURES / f"sec_share_history_{ticker.lower()}.json"
    if path.exists():
        for taxonomy, tags in load(path.name)["facts"].items():
            payload["facts"].setdefault(taxonomy, {}).update(tags)
    return payload


def patch_network(monkeypatch):
    monkeypatch.setattr(SecXbrlSource, "_fetch_json", lambda self, url: sec_fetch_json(url))
    monkeypatch.setattr(SecXbrlSource, "_fetch_text", lambda self, url: sec_fetch_text(url))
    monkeypatch.setattr(SecXbrlSource, "get_company_facts", _with_share_history)
    monkeypatch.setattr(yfinance_source.yf, "Ticker", RecordedTicker)
