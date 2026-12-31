"""Write the invented prices the tests use (tests/fixtures/README.md). Rates are the Federal Reserve's.

    python scripts/make_price_fixtures.py

The closes are made up: a base price that moves in small steps, on weekdays. They stand
for a price service passed by the user, so only their dates and splits need to be real.
"""
import json
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sharia_screener.datasources.fed_rates import FedRates  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
US = {"nvda": (150, [["2024-06-10", "10"]]), "aapl": (200, [])}
# Ticker: base price, statement date, statement currency.
FOREIGN = {"baba": (125, "2026-03-31", "CNY"), "bhp": (85, "2026-06-30", None),
           "cve": (30, "2026-09-30", "CAD"), "hmc": (25, "2026-03-31", "JPY")}


def closes(base, first, last):
    days = (first + timedelta(days=n) for n in range((last - first).days + 1))
    weekdays = [d for d in days if d.weekday() < 5]
    return {d.isoformat(): str(base + Decimal(n % 10) / 4) for n, d in enumerate(weekdays)}


def write(path, data):
    path.write_text(json.dumps(data, indent=1) + "\n")


def main():
    for name, (base, splits) in US.items():
        write(FIXTURES / f"price_history_{name}.json",
              {"closes": closes(base, date(2023, 6, 1), date(2026, 12, 17)), "splits": splits})
    for name, (base, day, currency) in FOREIGN.items():
        end = date.fromisoformat(day)
        rates = {}
        if currency:
            found = FedRates().per_usd(currency)
            rates[currency] = {d.isoformat(): str(r) for d, r in sorted(found.items()) if end - timedelta(days=7) <= d <= end}
        write(FIXTURES / "foreign" / name / "prices.json", {
            "rates": rates,
            "histories": {name.upper(): {"closes": closes(base, end.replace(day=1), end), "splits": []}}})


if __name__ == "__main__":
    main()
