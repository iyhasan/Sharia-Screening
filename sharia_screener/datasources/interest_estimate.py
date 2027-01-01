"""What a company's cash and investments can have earned when its filing gives no interest income.

An assumption, not a filed figure: each month, all it held earning the highest dollar rate the
Federal Reserve published for that month. docs/ESTIMATES.md section 9 has the check against
companies that do report their interest.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from sharia_screener.datasources.balance_sheet import tag_table

# A lender's interest comes from its loans, at rates cash never earns.
_LENDS = re.compile(r"^(Financing|Notes?|Loans?|Mortgage|FinanceLease|SalesTypeLease|NetInvestmentInLease).*(Receivable|Lease)")
_RESTRICTED = ("RestrictedCash", "RestrictedCashCurrent", "RestrictedCashNoncurrent",
               "RestrictedCashAndCashEquivalentsAtCarryingValue")
ZERO = Decimal("0")


def _holdings_tags() -> list:
    spec = tag_table()["deposits"]
    sides = [t for side in ("current", "noncurrent") for t in spec[side]["lines"] + spec[side]["note_tags"]]
    return [spec["cash"], *_RESTRICTED, *sides, *spec["mixed_investments"], *spec["may_also_hold"]]


def held(facts: dict, start: Optional[str], balance_date: Optional[str], instant) -> tuple:
    """({balance-sheet date: all cash and investments}, why there is none), from the period's start on.

    Lines that may hold one another are all added, which only makes it higher.
    """
    if not start or not balance_date:
        return None, "the period is not known"
    first = (date.fromisoformat(start) - timedelta(days=10)).isoformat()
    dates = {e["end"] for tag in ("Assets", "LiabilitiesAndStockholdersEquity")
             for entries in facts.get(tag, {}).get("units", {}).values() for e in entries
             if not e.get("start") and first <= e.get("end", "") <= balance_date}
    if balance_date not in dates or not any(d <= (date.fromisoformat(start) + timedelta(days=10)).isoformat() for d in dates):
        return None, "no balance sheet at the start of the period was found"
    for tag in facts:
        if _LENDS.match(tag) and any((instant(tag, d) or ZERO) > 0 for d in dates):
            return None, f"the company also lends ({tag})"
    totals = {d: sum((instant(t, d) or ZERO for t in _holdings_tags()), ZERO) for d in sorted(dates)}
    if not any(totals.values()):
        # Interest from something the balance sheet does not name cannot be estimated from it.
        return None, "no cash or investments are reported"
    return totals, None


def months(start: str, end: str) -> list:
    """The months whose middle lies in the period, so a 52- or 53-week year has twelve."""
    year, month = int(start[:4]), int(start[5:7])
    found = []
    while (middle := f"{year}-{month:02d}-15") <= end:
        if middle >= start:
            found.append(middle[:7])
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return found


def most_earned(totals: dict, unlisted: Decimal, start: str, end: str, rates) -> Decimal:
    """Each month: the larger balance of the two balance sheets around it, plus what they do not list, at that month's rate."""
    period = months(start, end)
    rate = rates(period)
    earned = ZERO
    for month in period:
        middle = f"{month}-15"
        around = [max((d for d in totals if d <= middle), default=None), min((d for d in totals if d > middle), default=None)]
        earned += (max(totals[d] for d in around if d) + unlisted) * rate[month] / 12
    return earned
