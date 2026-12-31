"""The range an unclear figure provably lies in (owner ruling 2026-12-30; docs/ESTIMATES.md section 6).

`figures` holds every us-gaap amount at the balance-sheet date by tag. `sheets` holds the
filing's own balance-sheet structure (filing_linkbase.balance_sheets), whose lines never
overlap. Both ends come from filed figures; where one cannot be proved there is none.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Optional

from sharia_screener.datasources.balance_sheet import LEASE_CELLS, tag_table
from sharia_screener.datasources.filing_linkbase import LIABILITIES_AND_EQUITY
from sharia_screener.datasources.sec_xbrl_source import (
    INVENTORY_TAGS, OPERATING_ROU_TAGS, PROPERTY_TAGS, REAL_ESTATE_INVENTORY_PARTS, REAL_ESTATE_INVENTORY_TAGS)
from sharia_screener.models import FigureRange

ZERO = Decimal("0")
CURRENT_DEBT = frozenset({"short_term", "long_term_current"})
# A caption with one of these is a figure after losses or expense, so interest income may be above it.
_NET_CAPTION = re.compile(r"\bnet\b|loss|expense|charge|\(", re.IGNORECASE)

# Income-statement lines that may hold interest income, and ones named alike that never do.
_MAY_HOLD_INTEREST = re.compile(r"Interest|Dividend|Invest|Financ|Loan|Other\w*Income|Nonoperating\w*Income")
_HOLDS_NO_INTEREST_INCOME = re.compile(
    r"^InterestExpense(Debt|Nonoperating|Operating|LongTermDebt)?$|^PreferredStockDividends|NoncontrollingInterest"
    r"|^GainsLossesOnSalesOfInvestmentRealEstate$|^IncomeLossFromEquityMethodInvestments$")

# Balance-sheet asset lines that may be interest-bearing securities, and ones named alike that are not.
_INVESTMENT = re.compile(r"Investment|Securit|Marketable|Deposit|Certificate|Trust|Fund")
_NO_INTEREST = re.compile(r"EquityMethod|RealEstate|Lease|Inventor|Regulatory|Propert|FundsHeldForClients")


def _listed(lines: dict) -> str:
    return " + ".join(f"{tag} {value}" for tag, value in lines.items())


def _face_lines(sheet: dict, root: str, wanted, figures: dict) -> dict:
    """The wanted lines under a total, never one inside another: a line found is not looked into."""
    found, seen, queue = {}, set(), [root]
    while queue:
        parent = queue.pop(0)
        children = sheet.get(parent, [])
        taken = [figures[c] for c, w in children if w == 1 and c in figures and wanted(c, children)]
        if parent in figures and sum(taken, ZERO) > figures[parent]:
            continue  # the figures do not fit this structure, so nothing under it is used
        for line, weight in children:
            if line in seen:
                continue
            seen.add(line)
            value = figures.get(line)
            if weight == 1 and value is not None and value > 0 and wanted(line, children):
                found[line] = value
            elif weight == 1:
                queue.append(line)
    return found


def _smallest(choices: list) -> dict:
    # Two balance sheets in one filing (a parent and its partnership): leave out the least.
    return min(choices, key=lambda lines: sum(lines.values(), ZERO), default={})


def _is_all_liabilities(figures: dict, sheet: dict) -> bool:
    """Whether the balance sheet shows Liabilities beside equity lines only, adding up to its total exactly."""
    beside = {line: weight for line, weight in sheet.get(LIABILITIES_AND_EQUITY, []) if line in figures}
    not_owed = {*tag_table()["ranges"]["equity"], *tag_table()["ranges"]["other_equity"]}
    return ("Liabilities" in beside and set(beside) - {"Liabilities"} <= not_owed
            and set(beside.values()) == {1}
            and sum((figures[line] for line in beside), ZERO) == figures.get(LIABILITIES_AND_EQUITY))


def _total_liabilities(figures: dict, sheets: list) -> Optional[tuple]:
    if sheets and all(_is_all_liabilities(figures, sheet) for sheet in sheets):
        return "Liabilities", figures["Liabilities"]
    choices = {}
    if "Liabilities" in figures:
        choices["Liabilities"] = figures["Liabilities"]
    whole = next((t for t in (LIABILITIES_AND_EQUITY, "Assets") if t in figures), None)
    equity = [figures[t] for t in tag_table()["ranges"]["equity"] if t in figures]
    if whole and equity:
        choices[f"{whole} less equity"] = figures[whole] - min(equity)
    if not choices:
        return None
    # The larger: a Liabilities tag on a subtotal, or equity outside both, can only raise the bound.
    label = max(choices, key=choices.get)
    return label, choices[label]


def _reported_leases(figures: dict) -> Decimal:
    def total(name):
        parts = figures.get(name + "Current", ZERO) + figures.get(name + "Noncurrent", ZERO)
        return max(figures.get(name, ZERO), parts)
    return max(total("FinanceLeaseLiability"), total("CapitalLeaseObligations"))


def _certain_debt(figures: dict, sheets: list, leases: Decimal) -> tuple:
    """The most debt shown without adding figures that could overlap: one tag, or the balance sheet's own lines."""
    concepts = tag_table()["debt"]["concepts"]

    def borrowed(lines):
        mixed = any(LEASE_CELLS & set(concepts[t]["cells"]) for t in lines)
        return sum(lines.values(), ZERO) - (leases if mixed else ZERO)

    tags = [t for t, spec in concepts.items() if not set(spec["cells"]) <= LEASE_CELLS]
    face = _smallest([_face_lines(s, LIABILITIES_AND_EQUITY, lambda line, _: line in tags, figures) for s in sheets])
    on_face = set().union(*(concepts[t]["cells"] for t in face if concepts[t]["level"] == "total"))
    # A note figure for debt the balance sheet also shows can be higher only for unamortised discount
    # (Marathon's 33,492 beside lines of 33,022), so it proves nothing more.
    notes = [{t: figures[t]} for t in tags if figures.get(t, ZERO) > 0 and not set(concepts[t]["cells"]) & on_face]
    best = max([face, *notes], key=borrowed)
    label = f"{_listed(best)}, the most that is certainly debt" if best else "0, as no debt tag is reported"
    if best and borrowed(best) != sum(best.values(), ZERO):
        label += f", less finance leases {leases}"
    return max(borrowed(best), ZERO), label


def debt_is_complete(figures: dict, sheets: list, components: list) -> bool:
    """Whether the filed balance sheet shows that the debt tags read are all of the debt.

    Either the combined debt total is itself a line of it, or its liabilities are exactly
    those tags and lines the taxonomy defines as something else, with nothing left over.
    """
    table = tag_table()
    counted = {tag for tag, value in components if value}
    named = {*table["ranges"]["not_debt"], *table["ranges"]["accrued"],
             *table["no_debt"]["current_lines"], *table["no_debt"]["noncurrent_lines"]}
    equity = [figures[t] for t in table["ranges"]["equity"] if t in figures]
    if not sheets or not equity or LIABILITIES_AND_EQUITY not in figures:
        return False
    total = max(figures[LIABILITIES_AND_EQUITY] - max(equity), figures.get("Liabilities", ZERO))

    def shown(sheet):
        lines = _face_lines(sheet, LIABILITIES_AND_EQUITY, lambda line, _: line in counted | named, figures)
        if table["debt"]["combined"] in counted & set(lines):
            return True
        return counted <= set(lines) and sum(lines.values(), ZERO) == total
    return all(shown(sheet) for sheet in sheets)


def debt_range(figures: dict, sheets: list, found: Optional[dict] = None) -> Optional[dict]:
    """Ranges for borrowings, and for borrowings with finance leases; None when neither end can be proved.

    High end: debt is a liability, so it is at most total liabilities less the separate
    balance-sheet lines that are not debt. A debt line under the filer's own tag, or under
    none, stays inside it. Adding up the known debt tags would not: Deere's own
    LongTermDebtAndFinanceLeasesNoncurrent is not among them.

    `found` is debt read without overlap but not shown to be all of it, by range name.
    """
    spec, concepts = tag_table()["ranges"], tag_table()["debt"]["concepts"]
    liabilities = _total_liabilities(figures, sheets)
    if liabilities is None:
        return None

    def not_debt(line, siblings):
        if line in spec["not_debt"]:
            return True
        if line not in spec["accrued"]:
            return False
        shown = [set(concepts[t]["cells"]) for t, _ in siblings if t in concepts and figures.get(t, ZERO) > 0]
        return CURRENT_DEBT <= set().union(*shown)

    label, total = liabilities
    left_out = _smallest([_face_lines(s, LIABILITIES_AND_EQUITY, not_debt, figures) for s in sheets])
    high = total - sum(left_out.values(), ZERO)
    top = f"at most {label} {total}" + (f" less the lines that are not debt ({_listed(left_out)})" if left_out else "")
    ranges = {}
    leases = _reported_leases(figures)
    for name, deducted in (("interest_bearing_debt", leases), ("borrowings_and_finance_leases", ZERO)):
        low, bottom = _certain_debt(figures, sheets, deducted)
        if found and found[name] > low:
            low, bottom = found[name], f"{found[name]}, the debt tags read"
        if low > high:
            return None
        ranges[name] = FigureRange(low, high, f"at least {bottom}; {top}")
    return ranges


def _other_investments(figures: dict, sheet: dict, counted) -> Optional[dict]:
    """Investment lines on the balance sheet under a tag not already counted; None when one has no amount.

    A line under the filer's own tag has no figure in companyfacts, so it is given all of
    its total that the tagged lines beside it do not explain.
    """
    found, queue = {}, ["Assets"]
    while queue:
        parent = queue.pop(0)
        children = sheet.get(parent, [])
        for line, weight in children:
            if line in counted or weight != 1:
                continue
            if line.startswith("Cash") or _NO_INTEREST.search(line) or not _INVESTMENT.search(line):
                queue.append(line)
            elif line in figures:
                found[line] = figures[line]
            elif parent not in figures:
                return None
            else:
                known = sum((figures[c] * w for c, w in children if c in figures), ZERO)
                found[f"the rest of {parent}, which holds {line},"] = max(figures[parent] - known, ZERO)
    return {t: v for t, v in found.items() if v > 0}


def securities_range(figures: dict, sheets: list) -> FigureRange:
    """Interest-bearing securities when the investment lines cannot be told apart.

    Low: none of the mixed long-term investments. High: all of them, and every other
    investment line added even where one may hold the next; no high end without the
    balance sheet's own structure, which shows investments under the filer's own tags.
    """
    spec = tag_table()["deposits"]

    def reported(tags):
        return {t: figures[t] for t in tags if figures.get(t, ZERO) > 0}

    certain, parts = ZERO, {}
    subtotal, cash = figures.get(spec["cash_and_short_term_investments"]), figures.get(spec["cash"])
    for side in ("current", "noncurrent"):
        lines = reported(spec[side]["lines"])
        # A note figure may also hold securities counted in cash equivalents, so it is never certain.
        least = max(lines.values(), default=ZERO)
        most = lines or reported(spec[side]["note_tags"])
        if side == "current" and subtotal is not None and cash is not None:
            rest = max(subtotal - cash, ZERO)
            least = min(least, rest) if lines else rest
            if rest > sum(most.values(), ZERO):
                most = {f"{spec['cash_and_short_term_investments']} less cash": rest}
        certain += least
        parts.update(most)
    high = sum(parts.values(), ZERO)
    unsplit = reported(spec["mixed_investments"] + spec["may_also_hold"])
    high += sum(unsplit.values(), ZERO)
    unlisted = [_other_investments(figures, s, {**parts, **unsplit}) for s in sheets]
    if not unlisted or None in unlisted:
        return FigureRange(certain, None, f"at least {certain}, the investments certain to count; no upper bound, as "
                           "the balance sheet's investment lines cannot all be read")
    more = max(unlisted, key=lambda lines: sum(lines.values(), ZERO))
    unsplit.update(more)
    high += sum(more.values(), ZERO)
    held = reported(spec["securities_totals"])
    why = f"at least {certain}, the investments certain to count; at most {_listed({**parts, **unsplit})}"
    if sum(held.values(), ZERO) > high:
        high = sum(held.values(), ZERO)
        why = f"at least {certain}, the investments certain to count; at most {_listed(held)}"
    return FigureRange(certain, high, why)


def tangible_range(figures: dict, sheets: list) -> Optional[FigureRange]:
    """Real assets when property or inventory cannot be read: at least the property, inventory and
    right-of-use assets that can, at most total assets less the balance-sheet lines that are never physical."""
    if "Assets" not in figures:
        return None
    known = {}
    # Tags of one kind can hold each other, so the largest counts, never their sum.
    for tags in (PROPERTY_TAGS, INVENTORY_TAGS + REAL_ESTATE_INVENTORY_TAGS + REAL_ESTATE_INVENTORY_PARTS, OPERATING_ROU_TAGS):
        tag = max(tags, key=lambda t: figures.get(t, ZERO))
        if figures.get(tag, ZERO) > 0:
            known[tag] = figures[tag]
    not_real = tag_table()["ranges"]["not_real_assets"]
    left_out = _smallest([_face_lines(s, "Assets", lambda line, _: line in not_real, figures) for s in sheets])
    low, high = sum(known.values(), ZERO), figures["Assets"] - sum(left_out.values(), ZERO)
    if low > high:
        return None
    return FigureRange(low, high, f"at least {_listed(known) or 'nothing'}; at most Assets {figures['Assets']}"
                       + (f" less the lines that are not real assets ({_listed(left_out)})" if left_out else ""))


def other_interest_lines(lines: list, tags: list) -> list:
    """Income-statement lines besides `tags` that may hold interest income too."""
    return [line for line in lines if line not in tags and _MAY_HOLD_INTEREST.search(line)
            and not _HOLDS_NO_INTEREST_INCOME.search(line)]


def is_gross(captions: list) -> bool:
    """Whether the filer's own captions show a figure before losses and expense; no caption shows nothing."""
    return bool(captions) and not any(_NET_CAPTION.search(c) for c in captions)
