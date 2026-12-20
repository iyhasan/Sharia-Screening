"""Record the price-history and share-count fixtures for the market_cap_date tests (needs network).

    python scripts/record_market_cap_fixtures.py [--env PATH_TO_.env] [TICKER ...]

Writes tests/fixtures/yahoo_history_<t>.json (daily Close, auto_adjust=False, and splits)
and tests/fixtures/sec_share_history_<t>.json (the companyfacts share-count tags only).
SEC_USER_AGENT comes from the environment, else from the .env file given with --env.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource  # noqa: E402
from sharia_screener.datasources.yfinance_source import YFinanceSource  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
TICKERS = ["NVDA", "AAPL"]
START, END = date(2023, 6, 1), date(2026, 12, 17)
SHARE_TAGS = {"dei": "EntityCommonStockSharesOutstanding", "us-gaap": "CommonStockSharesOutstanding"}


def user_agent(env_path):
    if os.getenv("SEC_USER_AGENT"):
        return os.environ["SEC_USER_AGENT"]
    for line in Path(env_path).read_text().splitlines():
        if line.startswith("SEC_USER_AGENT="):
            return line.split("=", 1)[1]
    sys.exit("no SEC_USER_AGENT")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", default=".env")
    parser.add_argument("tickers", nargs="*", default=TICKERS)
    args = parser.parse_args()
    sec, yahoo = SecXbrlSource(user_agent(args.env)), YFinanceSource()
    for ticker in args.tickers:
        closes, splits = yahoo.get_price_history(ticker, START, END)
        history = {"closes": {d.isoformat(): str(c) for d, c in sorted(closes.items())},
                   "splits": [[s.day.isoformat(), str(s.ratio)] for s in splits]}
        facts = sec.get_company_facts(ticker)["facts"]
        shares = {"facts": {tax: {tag: {"units": {"shares": [
            {k: v for k, v in e.items() if k != "frame"}
            for e in facts.get(tax, {}).get(tag, {}).get("units", {}).get("shares", [])
            if e["end"] >= "2023-01-01" and e["end"] <= END.isoformat()]}}}
            for tax, tag in SHARE_TAGS.items()}}
        name = ticker.lower()
        (FIXTURES / f"yahoo_history_{name}.json").write_text(json.dumps(history, indent=1) + "\n")
        (FIXTURES / f"sec_share_history_{name}.json").write_text(json.dumps(shares, indent=1) + "\n")
        print(ticker, len(closes), "closes,", len(splits), "splits")


if __name__ == "__main__":
    main()
