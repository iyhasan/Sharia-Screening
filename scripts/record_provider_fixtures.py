"""Re-record the SEC and Yahoo fixtures under tests/fixtures/ (needs network).

    python scripts/record_provider_fixtures.py [--env PATH_TO_.env] [TICKER ...]

SEC_USER_AGENT comes from the environment, else from the SEC_USER_AGENT line of the
.env file given with --env. Each payload is trimmed to the fields the providers read.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sharia_screener.datasources.balance_sheet import tag_table  # noqa: E402
from sharia_screener.datasources.sec_filing_source import READ_CONCEPTS  # noqa: E402
from sharia_screener.datasources.sec_xbrl_source import (  # noqa: E402
    INTEREST_TAGS, INTEREST_UPPER_BOUND_TAGS, INVENTORY_TAGS, OPERATING_ROU_TAGS,
    PROPERTY_TAGS,
)

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
# TAP (brewer) and LVS (casino) are sector-excluded: the screen reads only their profile.
# AKAM (convertible notes), WMT (finance leases) and ANET (no debt) cover the debt tag table.
TICKERS = ["AAPL", "MSFT", "NVDA", "GHC", "GOOGL", "BRK-B", "TAP", "LVS", "AKAM", "WMT", "ANET"]
# Tickers whose latest annual filing is recorded for SecFilingSource.
FILING_TICKERS = {"AAPL", "MSFT", "NVDA", "GHC", "GOOGL", "BRK-B", "AKAM", "WMT", "ANET"}
# Tickers with an unclear balance-sheet figure, so the filing's own structure is read for its range.
STRUCTURE_TICKERS = {"MSFT", "GOOGL", "BRK-B", "AKAM"}
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A"}

# Every tag SecXbrlSource.get_financials reads, by taxonomy.
SEC_TAGS = {
    "dei": ["EntityCommonStockSharesOutstanding"],
    "us-gaap": [
        "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Assets", *PROPERTY_TAGS, *INVENTORY_TAGS, *OPERATING_ROU_TAGS,
        "CashAndCashEquivalentsAtCarryingValue",
        "LongTermDebt", "LongTermDebtCurrent", "LongTermDebtNoncurrent", "DebtCurrent",
        "ShortTermBorrowings", "CommercialPaper",
        *INTEREST_TAGS, *INTEREST_UPPER_BOUND_TAGS,
    ],
}


def _balance_sheet_tags() -> list[str]:
    # The debt and deposits tag table (data/balance_sheet_tags.json), and the liabilities
    # the no-debt check adds up.
    table = tag_table()
    deposits = table["deposits"]
    tags = list(table["debt"]["concepts"])
    tags += ["Liabilities", "LiabilitiesCurrent", "LiabilitiesAndStockholdersEquity",
             "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "StockholdersEquity"]
    tags += table["no_debt"]["current_lines"] + table["no_debt"]["noncurrent_lines"]
    tags += [deposits["cash_and_short_term_investments"], *deposits["mixed_investments"]]
    for side in ("current", "noncurrent"):
        tags += deposits[side]["lines"] + deposits[side]["note_tags"]
    return tags


SEC_TAGS["us-gaap"] += [t for t in _balance_sheet_tags() if t not in SEC_TAGS["us-gaap"]]
# Entries ending before this are dropped; a tag with none left keeps its latest two,
# so stale-tag handling stays testable.
KEEP_FROM = "2025-01-01"
SUBMISSION_FILINGS = 5

YAHOO_BALANCE_ROWS = [
    "Total Assets", "Net PPE", "Inventory", "Cash And Cash Equivalents",
    "Cash And Cash Equivalents At Carrying Value", "Current Debt", "Short Long Term Debt",
    "Short Term Debt", "Long Term Debt", "Long Term Debt And Capital Lease Obligation",
]
YAHOO_INCOME_ROWS = ["Total Revenue", "TotalRevenue", "Operating Revenue"]
YAHOO_INFO_KEYS = ["shortName", "longName", "sector", "industry", "longBusinessSummary",
                   "marketCap", "sharesOutstanding", "impliedSharesOutstanding"]


def user_agent(env_path: str | None) -> str:
    value = os.getenv("SEC_USER_AGENT")
    if not value and env_path:
        for line in Path(env_path).read_text().splitlines():
            if line.startswith("SEC_USER_AGENT="):
                value = line.split("=", 1)[1].strip().strip("'\"")
                break
    if not value:
        sys.exit("SEC_USER_AGENT is not set; pass --env or export it")
    return value


def sec_get_bytes(url: str, agent: str) -> bytes:
    # SEC allows 10 requests a second; stay well under it.
    time.sleep(0.25)
    req = urllib.request.Request(url, headers={"User-Agent": agent})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def sec_get(url: str, agent: str) -> dict:
    return json.loads(sec_get_bytes(url, agent).decode("utf-8"))


def trim_facts(payload: dict) -> dict:
    facts = {}
    for taxonomy, tags in SEC_TAGS.items():
        source = payload.get("facts", {}).get(taxonomy, {})
        kept = {}
        for tag in tags:
            if tag not in source:
                continue
            units = {}
            for unit, entries in source[tag]["units"].items():
                recent = [e for e in entries if e["end"] >= KEEP_FROM]
                chosen = recent or sorted(entries, key=lambda e: e["end"])[-2:]
                units[unit] = [{k: v for k, v in e.items() if k != "frame"} for e in chosen]
            kept[tag] = {"units": units}
        facts[taxonomy] = kept
    return {"cik": payload["cik"], "entityName": payload["entityName"], "facts": facts}


def trim_submissions(payload: dict) -> dict:
    recent = payload["filings"]["recent"]
    keys = ["accessionNumber", "filingDate", "reportDate", "form", "primaryDocument"]
    # get_revenue_segments scans for the latest 10-K or 10-Q and SecFilingSource for the
    # latest annual form, so keep the list up to the first, plus the second in place.
    forms = recent["form"]
    count = next((i + 1 for i, f in enumerate(forms) if f in {"10-K", "10-Q"}), SUBMISSION_FILINGS)
    kept = list(range(count))
    annual = next((i for i, f in enumerate(forms) if f in ANNUAL_FORMS), None)
    if annual is not None and annual >= count:
        kept.append(annual)
    return {
        "cik": payload["cik"], "name": payload["name"], "sic": payload["sic"],
        "sicDescription": payload["sicDescription"],
        "filings": {"recent": {k: [recent[k][i] for i in kept] for k in keys}},
    }


def latest_annual(submissions: dict) -> tuple[str, str]:
    recent = submissions["filings"]["recent"]
    i = next(i for i, f in enumerate(recent["form"]) if f in ANNUAL_FORMS)
    return recent["accessionNumber"][i].replace("-", ""), recent["primaryDocument"][i]


def trim_instance(xml: bytes) -> bytes:
    prefixes = {}
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(xml), events=("start-ns",)):
        prefixes.setdefault(uri, prefix)
    for uri, prefix in prefixes.items():
        ET.register_namespace(prefix, uri)
    root = ET.fromstring(xml)

    def concept(elem):
        uri, _, local = elem.tag[1:].partition("}")
        return f"{prefixes.get(uri)}:{local}"

    facts = [e for e in root if e.get("contextRef") and e.get("unitRef") and concept(e) in READ_CONCEPTS]
    contexts = {e.get("contextRef") for e in facts}
    units = {e.get("unitRef") for e in facts}
    for elem in list(root):
        local = elem.tag.rpartition("}")[2]
        keep = (elem in facts or (local == "context" and elem.get("id") in contexts)
                or (local == "unit" and elem.get("id") in units))
        if not keep:
            root.remove(elem)
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def record_filing(ticker: str, cik: str, submissions: dict, agent: str) -> None:
    accession, _ = latest_annual(submissions)
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession}/"
    index = sec_get(base + "index.json", agent)
    items = [{"name": i["name"]} for i in index["directory"]["item"] if i["name"].endswith(".xml")]
    write_json(FIXTURES / f"sec_filing_index_{ticker.lower()}.json",
               {"directory": {"name": index["directory"]["name"], "item": items}})
    instance = next(i["name"] for i in items if i["name"].endswith("_htm.xml"))
    (FIXTURES / f"sec_filing_{ticker.lower()}.xml").write_bytes(trim_instance(sec_get_bytes(base + instance, agent)))


def trim_linkbase(xml: bytes) -> bytes:
    link, xlink = "{http://www.xbrl.org/2003/linkbase}", "{http://www.w3.org/1999/xlink}"
    ET.register_namespace("link", link[1:-1])
    ET.register_namespace("xlink", xlink[1:-1])
    trimmed = ET.Element(link + "linkbase")
    for part in ET.fromstring(xml).iter(link + "calculationLink"):
        named = {loc.get(xlink + "href").split("#")[-1] for loc in part.iter(link + "loc")}
        if {"us-gaap_Assets", "us-gaap_LiabilitiesAndStockholdersEquity"} <= named:
            trimmed.append(part)
    ET.indent(trimmed)
    return ET.tostring(trimmed, encoding="utf-8", xml_declaration=True)


def record_structure(ticker: str, agent: str) -> None:
    """The balance-sheet structure of the latest filing in the recorded submissions."""
    name = ticker.lower()
    submissions = json.loads((FIXTURES / f"sec_submissions_{name}.json").read_text())
    recent = submissions["filings"]["recent"]
    accession = next(a for a, f in zip(recent["accessionNumber"], recent["form"]) if f in {"10-K", "10-Q"})
    base = f"https://www.sec.gov/Archives/edgar/data/{int(submissions['cik'])}/{accession.replace('-', '')}/"
    index = sec_get(base + "index.json", agent)
    names = [i["name"] for i in index["directory"]["item"]]
    chosen = next(n for end in ("_cal.xml", ".xsd") for n in names if n.endswith(end))
    write_json(FIXTURES / f"sec_structure_index_{name}.json",
               {"directory": {"name": index["directory"]["name"], "item": [{"name": chosen}]}})
    (FIXTURES / f"sec_structure_{name}.xml").write_bytes(trim_linkbase(sec_get_bytes(base + chosen, agent)))


def frame_json(df, rows: list[str]) -> dict:
    def clean(v):
        return None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)

    present = [r for r in rows if r in df.index]
    return {
        "columns": [str(c.date()) for c in df.columns],
        "rows": {r: [clean(v) for v in df.loc[r]] for r in present},
    }


def write_facts_json(path: Path, data: dict) -> None:
    # One fact per line keeps the files reviewable in a diff.
    out = [f'{{"cik": {data["cik"]}, "entityName": {json.dumps(data["entityName"])}, "facts": {{']
    taxonomies = []
    for taxonomy, tags in data["facts"].items():
        tag_lines = []
        for tag, body in tags.items():
            unit_lines = []
            for unit, entries in body["units"].items():
                rows = ",\n".join(f"   {json.dumps(e)}" for e in entries)
                unit_lines.append(f'{json.dumps(unit)}: [\n{rows}\n  ]')
            tag_lines.append(f'  {json.dumps(tag)}: {{"units": {{' + ", ".join(unit_lines) + "}}")
        taxonomies.append(f' {json.dumps(taxonomy)}: {{\n' + ",\n".join(tag_lines) + "\n }")
    out.append(",\n".join(taxonomies))
    out.append("}}\n")
    path.write_text("\n".join(out))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=1) + "\n")


def record(tickers: list[str], agent: str, filings_only: bool = False) -> None:
    ticker_map = sec_get("https://www.sec.gov/files/company_tickers.json", agent)
    map_path = FIXTURES / "sec_company_tickers.json"
    # Recording some tickers keeps the others already recorded.
    kept_map = json.loads(map_path.read_text()) if map_path.exists() else {}
    kept_map.update({k: v for k, v in ticker_map.items() if v["ticker"] in tickers})
    write_json(map_path, kept_map)
    ciks = {v["ticker"]: str(v["cik_str"]).zfill(10) for v in kept_map.values()}

    for ticker in tickers:
        name = ticker.lower()
        cik = ciks[ticker]
        if not filings_only:
            facts = sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", agent)
            write_facts_json(FIXTURES / f"sec_companyfacts_{name}.json", trim_facts(facts))
        subs = sec_get(f"https://data.sec.gov/submissions/CIK{cik}.json", agent)
        write_json(FIXTURES / f"sec_submissions_{name}.json", trim_submissions(subs))
        if ticker in FILING_TICKERS:
            record_filing(ticker, cik, subs, agent)
        if ticker in STRUCTURE_TICKERS:
            record_structure(ticker, agent)
        if filings_only:
            print(f"recorded {ticker} submissions and filing")
            continue

        t = yf.Ticker(ticker)
        info = t.info
        write_json(FIXTURES / f"yahoo_{name}.json", {
            "info": {k: info.get(k) for k in YAHOO_INFO_KEYS},
            "balance_sheet": frame_json(t.balance_sheet, YAHOO_BALANCE_ROWS),
            "financials": frame_json(t.financials, YAHOO_INCOME_ROWS),
        })
        print(f"recorded {ticker}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", help=".env file holding SEC_USER_AGENT")
    parser.add_argument("--filings-only", action="store_true",
                        help="record only submissions and the latest annual filing")
    parser.add_argument("--structure-only", action="store_true",
                        help="record only the balance-sheet structure of the latest recorded filing")
    parser.add_argument("tickers", nargs="*", default=TICKERS)
    args = parser.parse_args()
    if args.structure_only:
        for ticker in sorted(STRUCTURE_TICKERS & {t.upper() for t in args.tickers}):
            record_structure(ticker, user_agent(args.env))
        return
    record([t.upper() for t in args.tickers], user_agent(args.env), args.filings_only)


if __name__ == "__main__":
    main()
