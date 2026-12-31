"""One currency per company: which one the statements are in, and its value in US dollars.

A filer may add US dollar "convenience translations" of some figures beside its own
currency. They cover only part of the statements, so they are dropped: every amount read
is in the currency the statements are kept in. docs/ESTIMATES.md section 7.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError

USD = "USD"
# The last close on or before the statement date, at most this many days earlier.
RATE_LOOKBACK_DAYS = 7
# The unit name SecXbrlSource reads amounts under.
_READ_UNIT = USD
_DOMESTIC_FORMS = ("10-K", "10-Q")


@dataclass(frozen=True)
class Rate:
    currency: str
    per_usd: Optional[Decimal]  # units of `currency` for one US dollar
    day: Optional[date]
    source: str
    problem: Optional[str] = None

    def describe(self) -> dict:
        return {"currency": self.currency, "per_usd": self.per_usd, "rate_date": self.day,
                "source": self.source, "unknown_reason": self.problem}

    def note(self) -> str:
        if self.problem:
            return (f"statements are in {self.currency} and could not be converted to US dollars ({self.problem}): "
                    "amounts are left as filed, and nothing that needs a US dollar price is given")
        return (f"statements are in {self.currency}; amounts were converted to US dollars at {self.per_usd} "
                f"{self.currency} per dollar on {self.day} ({self.source}); notes quoting filed figures are in {self.currency}")


def native(currencies: set) -> Optional[str]:
    """The statements' own currency among those total assets are filed in at one date; None when unclear."""
    own = sorted(c for c in currencies if c != USD)
    if len(own) == 1:
        return own[0]
    return USD if currencies == {USD} else None


def _is_currency(unit: str) -> bool:
    return len(unit) == 3 and unit.isalpha() and unit.isupper()


def statement_currency(facts: dict) -> Optional[str]:
    """The currency of the latest total assets in one taxonomy's companyfacts."""
    units = {u: [e for e in entries if e.get("end")]
             for u, entries in facts.get("Assets", {}).get("units", {}).items() if _is_currency(u)}
    if not any(units.values()):
        return None
    latest = max(e["end"] for entries in units.values() for e in entries)
    at_latest = {u: [e for e in entries if e["end"] == latest] for u, entries in units.items()}
    # A US filer's own statements are in dollars, whatever other unit one stray fact carries.
    if any(e.get("form", "").startswith(_DOMESTIC_FORMS) for e in at_latest.get(USD, [])):
        return USD
    return native({u for u, entries in at_latest.items() if entries})


def in_one_currency(facts: dict, currency: Optional[str]) -> dict:
    """The facts with only `currency`'s amounts, under the unit name the reader looks for."""
    if currency == USD:
        return facts
    view = {}
    for tag, body in facts.items():
        units = {u: entries for u, entries in body.get("units", {}).items() if not _is_currency(u)}
        if currency and currency in body.get("units", {}):
            units[_READ_UNIT] = body["units"][currency]
        view[tag] = {**body, "units": units}
    return view


def usd_rate(yf, currency: str, day: date) -> Rate:
    """The currency's rate on `day` from Yahoo's daily closes; without one it is unknown, never guessed."""
    if currency == USD:
        return Rate(USD, Decimal("1"), day, "statements are in US dollars")
    symbol = f"{currency}=X"
    try:
        closes, _ = yf.get_price_history(symbol, day - timedelta(days=RATE_LOOKBACK_DAYS), day)
    except UpstreamDataError as exc:
        return Rate(currency, None, None, "", str(exc))
    known = [d for d in closes if d <= day]
    source = f"Yahoo Finance daily close {symbol} ({currency} per US dollar)"
    if not known:
        return Rate(currency, None, None, source,
                    f"no {symbol} close on {day} or in the {RATE_LOOKBACK_DAYS} days before")
    return Rate(currency, closes[max(known)], max(known), source)


# Counts inside the SEC figures; every other Decimal in them is an amount.
_CENT = Decimal("0.01")
_NOT_AMOUNTS = {"shares_outstanding"}


def to_usd(value, rate: Rate):
    """Every amount in a figure, or in a list or dict of figures, converted at one rate."""
    if isinstance(value, Decimal):
        return (value / rate.per_usd).quantize(_CENT)
    if isinstance(value, dict):
        return {k: v if k in _NOT_AMOUNTS else to_usd(v, rate) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(to_usd(v, rate) for v in value)
    return value


def filing_in_one_currency(filing, currency: str):
    """The filing without amounts in any currency but the statements' own."""
    return replace(filing, facts=tuple(
        f for f in filing.facts if f.unit == currency or not _is_currency(f.unit)))
