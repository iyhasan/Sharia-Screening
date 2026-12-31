"""Record the share-count fixtures for the market_cap_date tests (needs network).

    python scripts/record_market_cap_fixtures.py [--env PATH_TO_.env] [TICKER ...]

Writes tests/fixtures/sec_share_history_<t>.json (the companyfacts share-count tags only).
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

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
TICKERS = ["NVDA", "AAPL"]
END = date(2026, 12, 17)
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
    sec = SecXbrlSource(user_agent(args.env))
    for ticker in args.tickers:
        facts = sec.get_company_facts(ticker)["facts"]
        shares = {"facts": {tax: {tag: {"units": {"shares": [
            {k: v for k, v in e.items() if k != "frame"}
            for e in facts.get(tax, {}).get(tag, {}).get("units", {}).get("shares", [])
            if e["end"] >= "2023-01-01" and e["end"] <= END.isoformat()]}}}
            for tax, tag in SHARE_TAGS.items()}}
        name = ticker.lower()
        (FIXTURES / f"sec_share_history_{name}.json").write_text(json.dumps(shares, indent=1) + "\n")
        print("recorded", ticker)


if __name__ == "__main__":
    main()
