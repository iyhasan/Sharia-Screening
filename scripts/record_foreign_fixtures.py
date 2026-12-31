"""Record the foreign-filer fixtures under tests/fixtures/foreign/ (needs network).

    python scripts/record_foreign_fixtures.py [--env PATH_TO_.env] [TICKER ...]

Runs the provider once per ticker and keeps each SEC and Yahoo answer it asked for,
trimmed to what the code reads. SEC_USER_AGENT is read as in record_provider_fixtures.py.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record_provider_fixtures as base  # noqa: E402
from sharia_screener.datasources import ifrs_statements as ifrs, statement_lines  # noqa: E402
from sharia_screener.datasources.sec_filing_source import READ_CONCEPTS, REVENUE_CONCEPTS  # noqa: E402
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource  # noqa: E402
from sharia_screener.datasources.yfinance_source import YFinanceSource  # noqa: E402
from sharia_screener.providers.unified_provider import UnifiedProvider  # noqa: E402

OUT = base.FIXTURES / "foreign"
TICKERS = ["BABA", "BHP", "CVE", "HMC"]
SCREENED_ON = date(2026, 12, 17)
COVER = {"TradingSymbol", "Security12bTitle", "EntityListingDepositoryReceiptRatio"}
INCOME = {*ifrs.REVENUE, ifrs.INTEREST, ifrs.FINANCE_INCOME, *ifrs.INTEREST_PARTS, *ifrs.INTEREST_RECEIVED}
NOTES = {"ifrs-full:Borrowings", "ifrs-full:LeaseLiabilities", "ifrs-full:NumberOfSharesOutstanding"}
_LINK = "{http://www.xbrl.org/2003/linkbase}"
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_XBRLDI = "{http://xbrl.org/2006/xbrldi}"


def trim_linkbase(text: str) -> str:
    """Only the calculation trees that hold total assets."""
    links = list(ET.fromstring(text).iter(_LINK + "calculationLink"))
    role = "{http://www.w3.org/1999/xlink}role"
    # A role's assets and liabilities may be in separate links.
    roles = {link.get(role) for link in links for loc in link.iter(_LINK + "loc")
             if loc.get("{http://www.w3.org/1999/xlink}href").endswith("_Assets")}
    links = [link for link in links if link.get(role) in roles]
    root = ET.Element(_LINK + "linkbase")
    root.extend(links)
    return ET.tostring(root, encoding="unicode")


def trim_instance(text: str, lines: set) -> str:
    """The facts the code reads, at the report date or for the year ending on it."""
    prefixes = {}
    parser = ET.iterparse(io.StringIO(text), events=("start-ns", "end"))
    for event, item in parser:
        if event == "start-ns":
            prefixes.setdefault(item[1], item[0])
            ET.register_namespace(*item)
    root = parser.root
    contexts = {c.get("id"): c for c in root.iter(_XBRLI + "context")}
    ends = {k: c.findtext(f"{_XBRLI}period/{_XBRLI}instant") or c.findtext(f"{_XBRLI}period/{_XBRLI}endDate")
            for k, c in contexts.items()}
    dimensions = {k: len(list(c.iter(_XBRLDI + "explicitMember"))) + len(list(c.iter(_XBRLDI + "typedMember")))
                  for k, c in contexts.items()}
    latest = max(ends[e.get("contextRef")] for e in root if e.tag.endswith("}Assets") and e.get("contextRef"))
    kept = []
    for elem in root:
        context = elem.get("contextRef")
        if context is None or ends[context] != latest:
            continue
        uri, _, local = elem.tag[1:].partition("}")
        concept = f"{prefixes.get(uri)}:{local}"
        depth = dimensions[context]
        cover = concept.startswith("dei:") and (local in COVER or concept in READ_CONCEPTS)
        if (cover or concept in lines and depth <= 1 or concept in INCOME and depth == 0
                or concept in REVENUE_CONCEPTS and depth <= 2 or concept in NOTES and depth <= 1
                or concept in READ_CONCEPTS and depth <= 1):
            kept.append(elem)
    used, units = {e.get("contextRef") for e in kept}, {e.get("unitRef") for e in kept}
    for elem in list(root):
        named = elem.get("id")
        if not (elem in kept or elem.tag == _XBRLI + "context" and named in used
                or elem.tag == _XBRLI + "unit" and named in units):
            root.remove(elem)
    return ET.tostring(root, encoding="unicode")


def trim_json(url: str, payload: dict, ticker: str) -> dict:
    if url == SecXbrlSource.TICKER_MAP_URL:
        return {k: v for k, v in payload.items() if v["ticker"] == ticker}
    if "companyfacts" in url:
        kept = base.trim_facts(payload)
        shares = payload["facts"].get("us-gaap", {}).get("CommonStockSharesOutstanding")
        if shares:
            kept["facts"]["us-gaap"]["CommonStockSharesOutstanding"] = {"units": {"shares": [
                e for e in shares["units"]["shares"] if e["end"] >= base.KEEP_FROM]}}
        return kept
    if "submissions" in url:
        recent = payload["filings"]["recent"]
        rows = [i for i, form in enumerate(recent["form"])
                if form in ("20-F", "40-F") or form in ("6-K", "6-K/A") and recent["isXBRL"][i]]
        keys = ("accessionNumber", "filingDate", "reportDate", "form", "isXBRL")
        return {**{k: payload[k] for k in ("cik", "name", "sic", "sicDescription")},
                "filings": {"recent": {k: [recent[k][i] for i in rows[:8]] for k in keys}}}
    names = [item["name"] for item in payload["directory"]["item"]]
    return {"directory": {"item": [{"name": n} for n in names if n.endswith((".xml", ".xsd"))]}}


def record(ticker: str, agent: str) -> None:
    texts, yahoo = {}, {"info": {}, "histories": {}}
    fetch, info, history = SecXbrlSource._fetch_text, YFinanceSource._info, YFinanceSource.get_price_history

    def fetch_and_keep(self, url):
        time.sleep(0.5)
        texts[url] = fetch(self, url)
        return texts[url]

    def info_and_keep(self, symbol):
        found = info(self, symbol)
        yahoo["info"] = {k: found.get(k) for k in base.YAHOO_INFO_KEYS if k != "longBusinessSummary"}
        return found

    def history_and_keep(self, symbol, start, end):
        closes, splits = history(self, symbol, start, end)
        kept = yahoo["histories"].setdefault(symbol, {"closes": {}, "splits": []})
        kept["closes"].update({str(d): str(c) for d, c in closes.items()})
        kept["splits"] = sorted({*map(tuple, kept["splits"]), *((str(s.day), str(s.ratio)) for s in splits)})
        return closes, splits

    SecXbrlSource._fetch_text = fetch_and_keep
    YFinanceSource._info, YFinanceSource.get_price_history = info_and_keep, history_and_keep
    try:
        provider = UnifiedProvider(sec_user_agent=agent)
        provider.get_company_profile(ticker)
        financials = provider.get_financials(ticker)
        provider.market_cap_for(ticker, "statement_date", financials, SCREENED_ON)
    finally:
        SecXbrlSource._fetch_text = fetch
        YFinanceSource._info, YFinanceSource.get_price_history = info, history

    folder = OUT / ticker.lower()
    folder.mkdir(parents=True, exist_ok=True)
    linkbases = [t for u, t in texts.items() if u.endswith(("_cal.xml", ".xsd"))]
    tree = statement_lines.calculation_roles([trim_linkbase(t) for t in linkbases])
    lines = {c for role in tree.values() for parent, children in role.items() for c in (parent, *(n for n, _ in children))}
    manifest = {}
    for number, (url, text) in enumerate(texts.items(), 1):
        name = f"{number:02d}_{url.rsplit('/', 1)[-1]}"
        manifest[url] = name
        if url.endswith(".json"):
            body = json.dumps(trim_json(url, json.loads(text), ticker), indent=1)
        elif url in {u for u in texts if u.endswith(("_cal.xml", ".xsd"))}:
            body = trim_linkbase(text)
        else:
            body = trim_instance(text, lines)
        (folder / name).write_text(body + "\n")
    # A few closes on each side of the dates used are enough.
    used = {str(financials.balance_sheet_date)[:7]}
    for recorded in yahoo["histories"].values():
        recorded["closes"] = {d: c for d, c in recorded["closes"].items() if d[:7] in used}
    base.write_json(folder / "yahoo.json", yahoo)
    base.write_json(folder / "manifest.json", manifest)
    print(f"recorded {ticker}: {sum(p.stat().st_size for p in folder.iterdir()) // 1024} KB")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", help=".env file holding SEC_USER_AGENT")
    parser.add_argument("tickers", nargs="*", default=TICKERS)
    args = parser.parse_args()
    agent = base.user_agent(args.env)
    for ticker in args.tickers:
        record(ticker.upper(), agent)


if __name__ == "__main__":
    main()
