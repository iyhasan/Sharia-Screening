"""The most interest a company can have earned when its filing gives none, for undisclosed_interest=high_estimate.

An assumption, not a filed figure: every dollar of cash and investments, at the highest total of
the period, earning a rate well above what cash and government debt have paid in US dollars.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sharia_screener.datasources.balance_sheet import tag_table

RATE = Decimal("0.10")
# A lender's interest comes from its loans, at rates cash never earns.
_LENDS = re.compile(r"^(Financing|Notes?|Loans?|Mortgage|FinanceLease|SalesTypeLease|NetInvestmentInLease).*(Receivable|Lease)")
_RESTRICTED = ("RestrictedCash", "RestrictedCashCurrent", "RestrictedCashNoncurrent",
               "RestrictedCashAndCashEquivalentsAtCarryingValue")
ZERO = Decimal("0")


def _holdings_tags() -> list:
    spec = tag_table()["deposits"]
    sides = [t for side in ("current", "noncurrent") for t in spec[side]["lines"] + spec[side]["note_tags"]]
    return [spec["cash"], *_RESTRICTED, *sides, *spec["mixed_investments"], *spec["may_also_hold"]]


def most_held(facts: dict, start: Optional[str], balance_date: Optional[str], instant) -> tuple:
    """The highest total of cash and investments from the period's start to the balance sheet, and why there is none.

    Lines that may hold one another are all added, which only makes it higher.
    """
    if not start or not balance_date:
        return None, "the period is not known"
    first = (date.fromisoformat(start) - timedelta(days=10)).isoformat()
    dates = {e["end"] for entries in facts.get("Assets", {}).get("units", {}).values() for e in entries
             if not e.get("start") and first <= e.get("end", "") <= balance_date}
    if balance_date not in dates or not any(d <= (date.fromisoformat(start) + timedelta(days=10)).isoformat() for d in dates):
        return None, "no balance sheet at the start of the period was found"
    for tag in facts:
        if _LENDS.match(tag) and any((instant(tag, d) or ZERO) > 0 for d in dates):
            return None, f"the company also lends ({tag})"
    return max(sum((instant(t, d) or ZERO for t in _holdings_tags()), ZERO) for d in dates), None
