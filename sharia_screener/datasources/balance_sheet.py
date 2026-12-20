"""Interest-bearing debt and deposits from us-gaap tags at one balance-sheet date.

The tag table is data/balance_sheet_tags.json; docs/ESTIMATES.md section 4b gives the rules.
`instant(tag)` is the tag's value at the date (None when missing or conflicting) and
`dated(tag)` says whether the tag has any entry at the date.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from typing import Callable, Optional

TAGS_PATH = Path(__file__).resolve().parent.parent / "data" / "balance_sheet_tags.json"
NO_DEBT_TAG = "no debt tag at the balance-sheet date"
LEASE_CELLS = frozenset({"lease_current", "lease_noncurrent"})
CELL_NAMES = {
    "short_term": "short-term borrowings",
    "long_term_current": "current long-term debt",
    "long_term_noncurrent": "non-current long-term debt",
}


@lru_cache(maxsize=None)
def tag_table() -> dict:
    with open(TAGS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


@dataclass(frozen=True)
class Line:
    tag: str
    value: Decimal
    cells: frozenset


@dataclass
class Debt:
    """total counts every component; borrowings leaves out the finance-lease lines it can separate."""
    total: Optional[Decimal] = None
    borrowings: Optional[Decimal] = None
    finance_leases: Optional[Decimal] = None
    components: list = field(default_factory=list)  # (tag, value) summed into total
    notes: list = field(default_factory=list)
    problem: Optional[str] = None  # why total is None


def _covers(lines: list, cells: frozenset) -> list:
    """Every set of lines whose cells do not overlap and together are exactly `cells`."""
    found = []
    for size in range(1, len(lines) + 1):
        for combo in combinations(lines, size):
            used = [c for line in combo for c in line.cells]
            if len(used) == len(set(used)) and set(used) == cells:
                found.append(combo)
    return found


def _one_cover(lines: list, kind: str):
    """The lines' cover when all covers give one sum; else (None, problem)."""
    if not lines:
        return (), None
    cells = frozenset().union(*(line.cells for line in lines))
    covers = _covers(lines, cells)
    if not covers:
        return None, f"the reported {kind} overlap without adding up: " + ", ".join(
            f"{line.tag} {line.value}" for line in lines)
    sums = {sum((line.value for line in cover), Decimal("0")) for cover in covers}
    if len(sums) > 1:
        return None, f"the reported {kind} give different totals: " + "; ".join(
            " + ".join(f"{line.tag} {line.value}" for line in cover) for cover in covers)
    return min(covers, key=len), None


def _reported(tags, instant, dated):
    lines, conflicting = {}, []
    for tag in tags:
        value = instant(tag)
        if value is not None:
            lines[tag] = value
        elif dated(tag):
            conflicting.append(tag)
    return lines, conflicting
