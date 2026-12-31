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
LONG_TERM = "long_term_noncurrent"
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
    # Why total may leave debt out; it is then only what is certainly owed, until the
    # balance sheet's own lines show it is all (figure_ranges.debt_is_complete).
    unproven: Optional[str] = None


def _totals_long_term(concept: dict) -> bool:
    return concept["level"] == "total" and LONG_TERM in concept["cells"]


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


def interest_bearing_debt(instant: Callable, dated: Callable) -> Debt:
    table = tag_table()["debt"]
    concepts = table["concepts"]
    values, conflicting = _reported(concepts, instant, dated)
    if conflicting:
        return Debt(problem="conflicting figures at the balance-sheet date for " + ", ".join(conflicting))
    if not values:
        return Debt(problem=NO_DEBT_TAG)

    derived, notes = {}, []
    combined = table["combined"]
    if combined in values and any(_totals_long_term(concepts[t]) for t in values if t != combined):
        notes.append(f"{combined} {values.pop(combined)} is not used beside the separate debt totals")
    # One balance-sheet line can carry the short-term tag there and the current long-term tag in a note (LITE, DVN, DOV).
    short = values.get("ShortTermBorrowings")
    instruments = [t for t, c in concepts.items() if c["level"] == "detail" and c["cells"] == ["short_term"] and values.get(t)]
    if short and short == values.get("LongTermDebtCurrent") and not instruments:
        notes.append(f"ShortTermBorrowings {values.pop('ShortTermBorrowings')} is the same amount as LongTermDebtCurrent; counted once")
    for total, current, noncurrent in table["identities"]:
        present = [t for t in (total, current, noncurrent) if t in values]
        if len(present) == 3 and values[total] != values[current] + values[noncurrent]:
            # The parts are the balance-sheet lines; a differing total is a note figure (e.g. face value).
            notes.append(f"{total} {values.pop(total)} differs from {current} + {noncurrent}; the parts are used")
        for known, missing in ((current, noncurrent), (noncurrent, current)):
            if present == sorted([total, known], key=[total, current, noncurrent].index):
                part = values[total] - values[known]
                if part < 0:
                    return Debt(problem=f"{known} {values[known]} exceeds {total} {values[total]}")
                derived[f"{total} - {known}"] = (part, missing)

    def line(tag, value, as_tag=None):
        return Line(tag, value, frozenset(concepts[as_tag or tag]["cells"]))

    totals = [line(t, v) for t, v in values.items() if concepts[t]["level"] == "total"]
    totals += [line(label, v, as_tag) for label, (v, as_tag) in derived.items()]
    chosen, problem = _one_cover(totals, "debt totals")
    if problem:
        return Debt(problem=problem)
    covered = frozenset().union(*(line.cells for line in chosen))

    details = [line(t, v) for t, v in values.items() if concepts[t]["level"] == "detail"]
    # A reported zero adds nothing wherever it sits.
    partial = [d for d in details if d.value and d.cells & covered and not d.cells <= covered]
    if partial:
        return Debt(problem="cannot tell whether " + ", ".join(f"{d.tag} {d.value}" for d in partial)
                    + " is inside the debt totals or a separate line")
    detail_chosen, problem = _one_cover([d for d in details if d.value and not d.cells & covered], "debt instruments")
    if problem:
        return Debt(problem=problem)
    chosen = list(chosen) + list(detail_chosen)
    covered = frozenset().union(*(line.cells for line in chosen))

    inside = [ln for ln in totals + details if ln not in chosen and ln.tag not in derived]
    for ln in inside:
        holding = sum((c.value for c in chosen if c.cells & ln.cells), Decimal("0"))
        if ln.value > holding:
            return Debt(problem=f"{ln.tag} {ln.value} exceeds the debt lines that should hold it ({holding})")

    total = sum((c.value for c in chosen), Decimal("0"))
    leases = sum((c.value for c in chosen if c.cells <= LEASE_CELLS), Decimal("0"))
    borrowings = total - leases
    notes.insert(0, "interest_bearing_debt = " + (" + ".join(f"{c.tag} {c.value}" for c in chosen)
                                                  or "0: every debt tag reported is zero"))
    mixed = [c for c in chosen if c.value and c.cells & LEASE_CELLS and not c.cells <= LEASE_CELLS]
    if mixed:
        lease_cells = frozenset().union(*(c.cells & LEASE_CELLS for c in mixed))
        lease_lines = [ln for ln in inside if ln.cells <= lease_cells]
        cover, _ = _one_cover(lease_lines, "finance-lease lines")
        if cover and frozenset().union(*(ln.cells for ln in cover)) == lease_cells:
            part = sum((ln.value for ln in cover), Decimal("0"))
            borrowings -= part
            leases += part
            notes.append("finance leases inside " + ", ".join(c.tag for c in mixed) + ": "
                         + " + ".join(f"{ln.tag} {ln.value}" for ln in cover)
                         + " (the taxonomy defines those totals to include them)")
        else:
            notes.append("borrowings may include finance leases: " + ", ".join(c.tag for c in mixed)
                         + " hold them and no finance-lease tag gives the part")
    if inside:
        notes.append("inside the figures above: " + ", ".join(ln.tag for ln in inside))
    for cell, name in CELL_NAMES.items():
        if cell not in covered:
            notes.append(f"no {name} tag at the balance-sheet date, counted as none")
    unproven = None
    if not any(LONG_TERM in c.cells for c in chosen if c in totals):
        named = ", ".join(f"{c.tag} {c.value}" for c in chosen if not c.cells <= LEASE_CELLS) or "no borrowing"
        unproven = f"the debt tags read ({named}) give no total of long-term debt, so other debt may be left out"
    elif any(c.tag == combined for c in chosen):
        unproven = f"{combined} is the only debt total and is not a line of the balance sheet, so it may be part of the debt"
    return Debt(total, borrowings, leases, [(c.tag, c.value) for c in chosen], notes, unproven=unproven)


def _adds_up(lines: dict, total: Decimal) -> Optional[list]:
    """Some of the lines that sum exactly to total, or None."""
    for size in range(1, len(lines) + 1):
        for combo in combinations(lines, size):
            if sum((lines[t] for t in combo), Decimal("0")) == total:
                return list(combo)
    return None


def reports_no_debt(instant: Callable) -> tuple:
    """(True, note) when the liabilities add up without a debt line; else (False, reason).

    A filer that tags no debt concept may still borrow under a tag of its own, which
    companyfacts leaves out, so no tag alone is never read as no debt.
    """
    spec = tag_table()["no_debt"]
    current = instant("LiabilitiesCurrent")
    total = instant("Liabilities")
    if total is None:
        both = instant("LiabilitiesAndStockholdersEquity")
        equity = instant("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
        equity = equity if equity is not None else instant("StockholdersEquity")
        total = None if both is None or equity is None else both - equity
    if current is None or total is None:
        return False, "no total or current liabilities to check that no debt line is left out"
    found = []
    for side, tags, amount in (("current", spec["current_lines"], current),
                               ("non-current", spec["noncurrent_lines"], total - current)):
        lines = {t: v for t in tags if (v := instant(t)) is not None}
        if len(lines) > spec["max_lines"]:
            return False, f"too many {side} liability lines to check"
        used = [] if amount == 0 else _adds_up(lines, amount)
        if used is None:
            return False, (f"{side} liabilities of {amount} do not add up from the non-debt lines tagged, "
                           "so a debt line under a tag of the filer's own cannot be ruled out")
        found.append(f"{side} {amount} = " + (" + ".join(f"{t} {lines[t]}" for t in used) or "0"))
    return True, "reports no debt: no debt tag, and the liabilities add up without one (" + "; ".join(found) + ")"


def _one_line(side: str, lines: dict) -> tuple:
    """(value, None) when the side's tags give one figure; else (None, problem)."""
    lines = {t: v for t, v in lines.items() if v}  # a reported zero adds nothing
    if not lines:
        return Decimal("0"), None
    values = sorted(set(lines.values()))
    if len(values) == 1:
        return values[0], None
    # The largest may be the total of the others (e.g. short-term investments holding time deposits).
    rest = sum((v for t, v in lines.items() if v != values[-1]), Decimal("0"))
    if rest == values[-1]:
        return values[-1], None
    return None, f"the {side} investment tags do not add up to one figure: " + ", ".join(
        f"{t} {v}" for t, v in lines.items())


def _side(spec: dict, instant: Callable) -> tuple:
    """The side's balance-sheet line tags, else its note-level tags, and whether they are note-level."""
    lines = {t: v for t in spec["lines"] if (v := instant(t)) is not None}
    if lines:
        return lines, False
    return {t: v for t in spec["note_tags"] if (v := instant(t)) is not None}, True


def interest_bearing_securities(instant: Callable, dated: Callable, cash: Optional[Decimal]) -> tuple:
    """(value, notes, problem): investments held apart from cash, current and non-current.

    AvailableForSaleSecuritiesDebtSecurities and other note totals also hold the securities
    counted in cash equivalents, so they are never added to cash.
    """
    spec = tag_table()["deposits"]
    sides = (spec["current"], spec["noncurrent"])
    tags = [t for s in sides for t in s["lines"] + s["note_tags"]]
    tags += spec["mixed_investments"] + [spec["cash_and_short_term_investments"]]
    _, conflicting = _reported(tags, instant, dated)
    if conflicting:
        return None, [], "conflicting figures at the balance-sheet date for " + ", ".join(conflicting)
    current, current_notes = _side(spec["current"], instant)
    noncurrent, noncurrent_notes = _side(spec["noncurrent"], instant)
    mixed = {t: v for t in spec["mixed_investments"] if (v := instant(t)) is not None and v}

    subtotal = instant(spec["cash_and_short_term_investments"])
    if subtotal is not None and cash is not None and not current_notes:
        current_value = subtotal - cash
        if current_value < 0 or any(v > current_value for v in current.values()):
            return None, [], (f"{spec['cash_and_short_term_investments']} {subtotal} less cash {cash} "
                              f"does not hold the current investment tags {current}")
        current_label = f"{spec['cash_and_short_term_investments']} {subtotal} - cash {cash}"
    else:
        current_value, problem = _one_line("current", current)
        if problem:
            return None, [], problem
        current_label = " = ".join(f"{t} {v}" for t, v in current.items() if v == current_value)
    if mixed and not noncurrent:
        return None, [], ("long-term investments " + ", ".join(f"{t} {v}" for t, v in mixed.items())
                          + " may hold debt securities and cannot be separated from equity holdings")
    noncurrent_value, problem = _one_line("non-current", noncurrent)
    if problem:
        return None, [], problem
    noncurrent_label = " = ".join(f"{t} {v}" for t, v in noncurrent.items() if v == noncurrent_value)

    notes = []
    for label, side, note_level in ((current_label, "current", current_notes),
                                    (noncurrent_label, "non-current", noncurrent_notes)):
        if not label:
            notes.append(f"interest-bearing securities, {side}: none reported, counted as none")
            continue
        notes.append(f"interest-bearing securities, {side}: {label}")
        if note_level:
            notes.append(f"{label.split()[0]} is a note figure (no {side} investments line is tagged); "
                         "it may also hold securities counted in cash equivalents")
    if mixed:
        notes.append("not counted: " + ", ".join(f"{t} {v}" for t, v in mixed.items())
                     + " (other long-term investments beside the securities lines)")
    notes.append("marketable securities and short-term investments may include equity securities, "
                 "which earn no interest; they are counted")
    return current_value + noncurrent_value, notes, None
