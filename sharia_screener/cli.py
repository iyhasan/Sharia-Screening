from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from typing import Dict

from sharia_screener.api import normalize_holdings, screen_many
from sharia_screener.exceptions import ConfigurationError, ScreeningError, ValidationError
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Sharia compliance screening tool")
    parser.add_argument("--ticker", type=str, help="Single ticker")
    parser.add_argument("--tickers", type=str, help="Comma-separated tickers")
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

    args = parser.parse_args()

    tickers = []
    if args.ticker:
        tickers.append(args.ticker)
    if args.tickers:
        tickers.extend([t.strip() for t in args.tickers.split(",") if t.strip()])
    if not tickers:
        raise SystemExit("Provide --ticker or --tickers")

    try:
        holdings = parse_holdings(args.holdings) if args.holdings else {}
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

        results = screen_many(tickers, provider, holdings=holdings, fail_on_insufficient_data=False)
        print(json.dumps({"results": [asdict(r) for r in results]}, indent=2, default=_decimal_to_str))
    except ScreeningError as exc:
        raise SystemExit(f"Screening failed: {exc}") from exc
    # Every ticker is printed first; a non-zero code then tells scripts that some
    # ticker got no verdict. 3 keeps it apart from argparse's 2 and errors' 1.
    if any(r.status == "insufficient_data" for r in results):
        raise SystemExit(INSUFFICIENT_DATA_EXIT_CODE)


if __name__ == "__main__":
    main()
