"""Re-record the SEC and Yahoo fixtures under tests/fixtures/ (needs network).

    python scripts/record_provider_fixtures.py [--env PATH_TO_.env] [TICKER ...]

SEC_USER_AGENT comes from the environment, else from the SEC_USER_AGENT line of the
.env file given with --env. Each payload is trimmed to the fields the providers read.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

import yfinance as yf

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
TICKERS = ["AAPL", "MSFT", "NVDA", "GHC"]

# Every tag SecXbrlSource.get_financials reads, by taxonomy.
SEC_TAGS = {
    "dei": ["EntityCommonStockSharesOutstanding"],
    "us-gaap": [
        "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Assets", "NetTangibleAssets",
        "PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipmentNetIncludingCapitalizedInterest",
        "InventoryNet", "InventoryFinishedGoods",
        "AccountsReceivableNetCurrent", "AccountsReceivableNet", "ReceivablesNetCurrent",
        "OperatingLeaseRightOfUseAsset", "CashAndCashEquivalentsAtCarryingValue",
        "Goodwill", "IntangibleAssets",
        "LongTermDebt", "LongTermDebtCurrent", "LongTermDebtNoncurrent", "DebtCurrent",
        "ShortTermBorrowings", "CommercialPaper",
        "InterestAndDividendIncomeOperating", "InterestIncome", "InvestmentIncomeInterest",
        "InterestIncomeNonoperating",
    ],
}
# Entries ending before this are dropped; a tag with none left keeps its latest two,
# so stale-tag handling stays testable.
KEEP_FROM = "2025-01-01"
SUBMISSION_FILINGS = 5

YAHOO_BALANCE_ROWS = [
    "Total Assets", "Net Tangible Assets", "Cash And Cash Equivalents",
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


def sec_get(url: str, agent: str) -> dict:
    # SEC allows 10 requests a second; stay well under it.
    time.sleep(0.25)
    req = urllib.request.Request(url, headers={"User-Agent": agent})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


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
    keys = ["accessionNumber", "filingDate", "form", "primaryDocument"]
    # get_revenue_segments scans for the latest 10-K or 10-Q, so keep the list up to it.
    forms = recent["form"]
    count = next((i + 1 for i, f in enumerate(forms) if f in {"10-K", "10-Q"}), SUBMISSION_FILINGS)
    return {
        "cik": payload["cik"], "name": payload["name"], "sic": payload["sic"],
        "sicDescription": payload["sicDescription"],
        "filings": {"recent": {k: recent[k][:count] for k in keys}},
    }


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


def record(tickers: list[str], agent: str) -> None:
    ticker_map = sec_get("https://www.sec.gov/files/company_tickers.json", agent)
    kept_map = {k: v for k, v in ticker_map.items() if v["ticker"] in tickers}
    write_json(FIXTURES / "sec_company_tickers.json", kept_map)
    ciks = {v["ticker"]: str(v["cik_str"]).zfill(10) for v in kept_map.values()}

    for ticker in tickers:
        name = ticker.lower()
        cik = ciks[ticker]
        facts = sec_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", agent)
        write_facts_json(FIXTURES / f"sec_companyfacts_{name}.json", trim_facts(facts))
        subs = sec_get(f"https://data.sec.gov/submissions/CIK{cik}.json", agent)
        write_json(FIXTURES / f"sec_submissions_{name}.json", trim_submissions(subs))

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
    parser.add_argument("tickers", nargs="*", default=TICKERS)
    args = parser.parse_args()
    record([t.upper() for t in args.tickers], user_agent(args.env))


if __name__ == "__main__":
    main()
