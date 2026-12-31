from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal
from typing import Dict, List

from sharia_screener.api import normalize_holdings, screen_many
from sharia_screener.exceptions import ConfigurationError, ScreeningError, ValidationError
from sharia_screener.funds import FundResult, screen_fund
from sharia_screener.guide import guide_text
from sharia_screener.providers.local_json import LocalJsonProvider
from sharia_screener.providers.unified_provider import UnifiedProvider

INSUFFICIENT_DATA_EXIT_CODE = 3


def _decimal_to_str(value: object) -> str:
    # Strings, not floats, so money and ratios keep their exact Decimal value.
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def parse_holdings(value: str) -> Dict[str, Decimal]:
    try:
        # Decimal, not float, so a share count keeps every digit given.
        payload = json.loads(value, parse_float=Decimal)
    except json.JSONDecodeError as exc:
        raise ValidationError("Invalid JSON for --holdings") from exc
    if not isinstance(payload, dict):
        raise ValidationError("--holdings must be a JSON object of ticker to share count")
    return normalize_holdings(payload)


def parse_rulings(values: List[str]) -> Dict[str, str]:
    """--ruling POINT=VARIANT pairs; the names themselves are checked against the rulebook."""
    rulings: Dict[str, str] = {}
    for value in values:
        point, sep, variant = value.partition("=")
        if not sep or not point.strip() or not variant.strip():
            raise ValidationError(f"--ruling must be DECISION_POINT=VARIANT, got {value!r}")
        if point.strip() in rulings:
            raise ValidationError(f"--ruling gives {point.strip()} more than once")
        rulings[point.strip()] = variant.strip()
    return rulings


def load_json_file(path: str | None) -> dict:
    if not path:
        return {}
    if not os.path.exists(path):
        raise ConfigurationError(f"File not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON file: {path}") from exc


def fund_json(result: FundResult) -> dict:
    """The fund without its stocks' full reports, which would be megabytes; --ticker gives one."""
    fund = asdict(replace(result, rulings={}))
    del fund["rulings"]
    return fund


def main() -> None:
    parser = argparse.ArgumentParser(description="Sharia compliance screening tool")
    parser.add_argument("--ticker", type=str, help="Single ticker")
    parser.add_argument("--tickers", type=str, help="Comma-separated tickers")
    parser.add_argument("--fund", type=str, help="ETF or mutual fund ticker: what it holds and how each stock screens")
    parser.add_argument(
        "--max-stocks",
        type=int,
        default=None,
        help="With --fund, screen only this many of its largest stocks (default all; 0 lists the holdings)",
    )
    parser.add_argument(
        "--provider",
        type=str,
        default=os.getenv("SHARIA_PROVIDER", "local"),
        choices=["local", "unified"],
        help="Data provider to use",
    )
    parser.add_argument(
        "--data",
        type=str,
        default=os.getenv("SHARIA_DATA_PATH"),
        help="Path to local JSON data (for local provider)",
    )
    parser.add_argument(
        "--json",
        type=str,
        help="Inline JSON payload for local provider (overrides --data)",
    )
    parser.add_argument(
        "--sec-user-agent",
        type=str,
        default=os.getenv("SEC_USER_AGENT"),
        help="SEC requires a descriptive User-Agent (or set SEC_USER_AGENT env var)",
    )
    parser.add_argument(
        "--segment-rules",
        type=str,
        default=os.getenv("SHARIA_SEGMENT_RULES_PATH"),
        help="Path to segment classification rules (SEC provider)",
    )
    parser.add_argument(
        "--holdings",
        type=str,
        help="JSON map of holdings, e.g. '{""AAPL"": 10}'",
    )

    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="Rulings profile from sharia_screener/data/rulings.json (default owner_default)",
    )
    parser.add_argument(
        "--ruling",
        action="append",
        default=[],
        metavar="DECISION_POINT=VARIANT",
        help="Replace one decision point's variant, e.g. --ruling headline_basis=market_cap_only; repeatable",
    )

    parser.add_argument(
        "--company-reviews",
        type=str,
        default=os.getenv("SHARIA_COMPANY_REVIEWS_PATH"),
        help="Path to your own readings of single companies, by SEC CIK (docs/COMPANY-REVIEWS.md)",
    )

    parser.add_argument(
        "--guide",
        action="store_true",
        help="Explain the rules of the chosen profile, with links to their sources, and exit",
    )

    args = parser.parse_args()

    if args.guide:
        try:
            print(guide_text(args.profile, parse_rulings(args.ruling)))
        except ScreeningError as exc:
            raise SystemExit(f"Guide failed: {exc}") from exc
        return

    tickers = []
    if args.ticker:
        tickers.append(args.ticker)
    if args.tickers:
        tickers.extend([t.strip() for t in args.tickers.split(",") if t.strip()])
    if args.fund and tickers:
        raise SystemExit("Provide --fund or tickers, not both")
    if not tickers and not args.fund:
        raise SystemExit("Provide --ticker, --tickers or --fund")

    try:
        holdings = parse_holdings(args.holdings) if args.holdings else {}
        rulings = parse_rulings(args.ruling)
        reviews = load_json_file(args.company_reviews)
        if isinstance(reviews, dict) and "companies" in reviews:
            reviews = reviews["companies"]
        if args.provider == "local":
            if args.json:
                try:
                    payload = json.loads(args.json)
                except json.JSONDecodeError as exc:
                    raise ValidationError("Invalid JSON for --json payload") from exc
                provider = LocalJsonProvider(payload)
            else:
                if not args.data:
                    raise ConfigurationError("--data is required for local provider")
                provider = LocalJsonProvider(args.data)
        else:
            segment_rules = load_json_file(args.segment_rules)
            provider = UnifiedProvider(sec_user_agent=args.sec_user_agent, segment_rules=segment_rules)

        if args.fund:
            fund = screen_fund(args.fund, provider, max_stocks=args.max_stocks, profile=args.profile,
                               rulings=rulings, company_reviews=reviews)
            print(json.dumps({"fund": fund_json(fund)}, indent=2, default=_decimal_to_str))
            return

        results = screen_many(
            tickers, provider, holdings=holdings, fail_on_insufficient_data=False,
            profile=args.profile, rulings=rulings, company_reviews=reviews,
        )
        print(json.dumps({"results": [asdict(r) for r in results]}, indent=2, default=_decimal_to_str))
    except ScreeningError as exc:
        raise SystemExit(f"Screening failed: {exc}") from exc
    # Every ticker is printed first; a non-zero code then tells scripts that some
    # ticker got no verdict. 3 keeps it apart from argparse's 2 and errors' 1.
    if any(r.status == "insufficient_data" for r in results):
        raise SystemExit(INSUFFICIENT_DATA_EXIT_CODE)


if __name__ == "__main__":
    main()
