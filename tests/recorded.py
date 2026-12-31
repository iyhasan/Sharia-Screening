"""Serve the recorded SEC payloads and price histories in tests/fixtures/ at the network boundary."""
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.market_cap_history import Split
from sharia_screener.providers import unified_provider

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


def price_history(recorded, start, end):
    """(closes, splits) as a split-adjusted price source gives them, from a recorded history."""
    first, last = start.isoformat(), end.isoformat()
    return ({date.fromisoformat(d): Decimal(c) for d, c in recorded["closes"].items() if first <= d <= last},
            [Split(date.fromisoformat(d), Decimal(str(r))) for d, r in recorded["splits"] if first <= d <= last])


class RecordedPrices:
    """A licensed price source's part, played by recorded histories; a ticker without one has no price."""
    name = "recorded price history"

    def get_price_history(self, ticker, start, end):
        path = FIXTURES / f"price_history_{ticker.lower()}.json"
        return price_history(load(path.name) if path.exists() else {"closes": {}, "splits": []}, start, end)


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
    monkeypatch.setattr(unified_provider, "SecPriceSource", lambda sec: RecordedPrices())


def with_market_cap(unified, value):
    """No price history is recorded for these tickers, so the figure is given."""
    unified.market_cap_for = lambda ticker, method, financials, today: {
        "method": method, "value": Decimal(value), "date": financials.balance_sheet_date, "source": "test",
        "unknown_reason": None}
    return unified
