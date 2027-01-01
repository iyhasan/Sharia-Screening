"""The screener's figures from an IFRS filer's own XBRL instance.

SEC's companyfacts carries no IFRS fact filed after early 2026 and never a filer's own
tags, so both statements are read from the filing. Each balance-sheet line is sorted by
data/ifrs_tags.json; a line that cannot be sorted leaves the figure unknown, with the
range it lies in, and is named. docs/ESTIMATES.md section 7.
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sharia_screener.datasources import currency
from sharia_screener.datasources.statement_lines import (
    ASSETS, BalanceSheet, adds_up, balance_sheet, calculation_roles, reported,
)

_FILE = Path(__file__).parent.parent / "data" / "ifrs_tags.json"
_ZERO = Decimal("0")
REVENUE = ("ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers", "ifrs-full:RevenueFromSaleOfGoods")
INTEREST = "ifrs-full:RevenueFromInterest"
FINANCE_INCOME = "ifrs-full:FinanceIncome"
# Interest on some of the assets only: each shows whether RevenueFromInterest is the whole.
INTEREST_PARTS = (
    "ifrs-full:InterestIncomeOnDeposits", "ifrs-full:InterestIncomeOnCashAndCashEquivalents",
    "ifrs-full:InterestIncomeForFinancialAssetsMeasuredAtAmortisedCost",
    "ifrs-full:InterestIncomeOnOtherFinancialAssets", "ifrs-full:InterestRevenueCalculatedUsingEffectiveInterestMethod",
)
INTEREST_RECEIVED = (
    "ifrs-full:InterestReceivedClassifiedAsOperatingActivities",
    "ifrs-full:InterestReceivedClassifiedAsInvestingActivities",
    "ifrs-full:FinanceIncomeReceivedClassifiedAsOperatingActivities",
)
# Cash received follows the income by some months, so it may be above it, but not by more than this.
RECEIVED_ABOVE_INCOME = Decimal("1.25")
_BORROWINGS_TOTAL = "ifrs-full:Borrowings"
_LEASES_NOT_GIVEN = "it leases assets, and the filing data gives no figure for its lease liabilities"
# A total of borrowings that leaves these lines out shows they hold none; a disposal group's may still.
_CLEARED_BY_TOTAL = "LiabilitiesIncludedInDisposalGroups"


@lru_cache(maxsize=1)
def tag_table() -> dict:
    return json.loads(_FILE.read_text())


def total_assets_currency(filing) -> Optional[str]:
    """The currency of the filing's IFRS total assets at its report date; None when it has none."""
    return currency.native({f.unit for f in filing.facts if f.concept == ASSETS and not f.dimensions
                            and f.start is None and f.end == filing.report_date})


def _listed(lines: list) -> str:
    return ", ".join(f"{line.concept} {line.value}" for line in lines)


class _Lines:
    def __init__(self, lines: tuple, roles: dict):
        self.lines = [line for line in lines if line.value]
        self.present = {roles.get(line.concept) for line in lines}
        self.roles = roles

    def of(self, *roles) -> list:
        return [line for line in self.lines if self.roles.get(line.concept) in roles]

    def total(self, *roles) -> Decimal:
        return sum((line.value for line in self.of(*roles)), _ZERO)


def _noted_leases(amounts: dict) -> Decimal:
    """All lease liabilities as the filing's notes give them; 0 when they give none."""
    parts = [amounts.get(f"ifrs-full:{part}LeaseLiabilities") for part in ("Current", "Noncurrent")]
    return max(amounts.get("ifrs-full:LeaseLiabilities") or _ZERO, sum((v for v in parts if v), _ZERO))


def _unlisted_leases(noted: Decimal, leases: Decimal, lines, amounts: dict, sheet: BalanceSheet) -> Optional[tuple]:
    """(the most that leases can add to the lines read, why). None: there are leases, and no figure for them.

    A filer may put its lease liabilities inside borrowings or inside "other liabilities"; without
    a line of their own nothing shows which, so they are never taken as counted.
    """
    if noted > leases and not adds_up([noted], leases, sheet.unit):
        return noted - leases, (f"at most with {noted - leases} of the lease liabilities in the notes ({noted}), "
                                "which no line of the balance sheet shows and may sit in other liabilities")
    leased = amounts.get("ifrs-full:RightofuseAssets") or lines.of("right_of_use")
    if not noted and not leases and leased:
        return None
    return _ZERO, ""


def debt_of(sheet: BalanceSheet, roles: dict, amounts: dict) -> dict:
    if sheet.problem:
        return {"debt_problem": sheet.problem, "debt_notes": []}
    lines = _Lines(sheet.liabilities, roles)
    borrowed, leases = lines.total("borrowings"), lines.total("lease_liabilities")
    unclear = lines.of("may_hold_debt", None)
    own_total = amounts.get(_BORROWINGS_TOTAL)
    notes = [f"interest_bearing_debt = the balance sheet's borrowings lines: {_listed(lines.of('borrowings')) or 'none'}; "
             "every liability line was read and they add up to total liabilities"]
    whole = own_total is not None and own_total > 0 and (
        adds_up([own_total], borrowed, sheet.unit) or bool(leases) and adds_up([own_total], borrowed + leases, sheet.unit))
    noted = _noted_leases(amounts)
    if not lines.of("lease_liabilities"):
        if noted and own_total and adds_up([own_total, noted], borrowed, sheet.unit):
            borrowed, leases, whole = own_total, noted, True
            notes.append(f"the borrowings lines hold lease liabilities of {noted}, which the filer's own total of "
                         f"borrowings ({_BORROWINGS_TOTAL} {own_total}) leaves out; they are counted apart")
    if whole:
        cleared = [line for line in unclear if roles.get(line.concept) and _CLEARED_BY_TOTAL not in line.concept]
        if cleared:
            notes.append(f"{_listed(cleared)} hold no borrowings: the filer's own total ({_BORROWINGS_TOTAL} "
                         f"{own_total}) equals the borrowings lines")
        unclear = [line for line in unclear if line not in cleared]
    unlisted = _unlisted_leases(noted, leases, lines, amounts, sheet)
    if not unclear:
        found = {"interest_bearing_debt": borrowed, "finance_leases": leases, "debt_notes": notes}
        if unlisted is None or unlisted[0]:
            most, why = unlisted or (None, _LEASES_NOT_GIVEN)
            low = borrowed + leases
            found["finance_leases"] = None
            found["ranges"] = {"borrowings_and_finance_leases": (
                low, None if most is None else low + most, f"at least the balance sheet's lines {low}; {why}")}
            notes.append(f"finance_leases unknown: {why}")
        elif not leases:
            notes.append("no lease liability anywhere in the filing data, counted as none")
        return found
    high = borrowed + sum((max(line.value, _ZERO) for line in unclear), _ZERO)
    most, lease_why = unlisted or (None, _LEASES_NOT_GIVEN)
    why = (f"at least the borrowings lines {borrowed}; at most those with every liability line that could hold "
           f"borrowings ({_listed(unclear)})")
    return {"debt_problem": f"cannot tell whether {_listed(unclear)} holds interest-bearing debt", "debt_notes": notes,
            "ranges": {"interest_bearing_debt": (borrowed, high, why),
                       "borrowings_and_finance_leases": (
                           borrowed + leases, None if most is None else high + leases + most,
                           f"{why}; plus all lease liabilities {leases}" + (f"; {lease_why}" if lease_why else ""))}}


def deposits_of(sheet: BalanceSheet, roles: dict) -> dict:
    if sheet.problem:
        return {"securities_problem": sheet.problem, "securities_notes": []}
    lines = _Lines(sheet.assets, roles)
    held, unclear = lines.total("securities"), lines.of("may_hold_securities", None)
    found = {"cash_equivalents": lines.total("cash") if "cash" in lines.present else None,
             "securities_notes": [f"interest_bearing_securities = {_listed(lines.of('securities')) or 'none'}"]}
    if not unclear:
        return {**found, "interest_bearing_securities": held}
    high = held + sum((max(line.value, _ZERO) for line in unclear), _ZERO)
    why = f"at least {held}, the lines certain to count; at most with {_listed(unclear)}"
    return {**found, "securities_problem": f"cannot tell whether {_listed(unclear)} holds deposits or debt securities",
            "ranges": {"interest_bearing_securities": (held, high, why)}}


def tangible_of(sheet: BalanceSheet, roles: dict) -> dict:
    if sheet.problem:
        return {"tangible_assets_notes": [f"tangible_assets unknown: {sheet.problem}"]}
    lines = _Lines(sheet.assets, roles)
    real, unclear = lines.of("property", "right_of_use", "inventory"), lines.of("may_be_tangible", None)
    total = sum((line.value for line in real), _ZERO)
    if not unclear:
        return {"tangible_assets": total,
                "tangible_assets_notes": [f"tangible_assets = real assets only: {_listed(real) or 'none'}"]}
    high = total + sum((max(line.value, _ZERO) for line in unclear), _ZERO)
    return {"tangible_assets_notes": [f"tangible_assets unknown: cannot tell whether {_listed(unclear)} is a real asset"],
            "ranges": {"tangible_assets": (total, high, f"at least {_listed(real) or 'nothing'}; at most with "
                                                        f"{_listed(unclear)}")}}


def _interest(year, start: str, end: str) -> dict:
    """Interest income for the year, only when the filing does not show it to be a part of the whole."""
    detail = {"status": "not_reported", "value": None, "tag": None, "operating": None,
              "period": f"FY {start} to {end}", "upper_bound": None, "notes": []}
    value, finance = year(INTEREST), year(FINANCE_INCOME)
    tag = INTEREST
    parts = {t: v for t in INTEREST_PARTS if (v := year(t)) is not None}
    if value is None and finance is not None:
        tag = next((t for t, v in parts.items() if v == finance), INTEREST)
        value = parts.get(tag)
    above = {t: v for t, v in parts.items() if value is not None and v > value}
    above.update({t: v for t in INTEREST_RECEIVED if value is not None and (v := year(t) or _ZERO) > value * RECEIVED_ABOVE_INCOME})
    if value is not None and not above:
        detail.update(value=value, tag=tag, status="reported_zero" if value == 0 else "reported",
                      operating=finance is None or finance < value)
        return detail
    if above:
        detail["notes"].append(f"{tag} {value} is only a part of the interest income: the filing also gives "
                               + ", ".join(f"{t} {v}" for t, v in above.items()))
    if finance is not None:
        detail["upper_bound"] = {"tag": FINANCE_INCOME, "value": finance, "strict": False}
    return detail


def _fiscal_year(filing, unit: str) -> tuple:
    for concept in REVENUE:
        starts = {f.start for f in filing.facts if f.concept == concept and not f.dimensions and f.start
                  and f.unit == unit and f.end == filing.report_date
                  and 350 <= (date.fromisoformat(f.end) - date.fromisoformat(f.start)).days <= 380}
        if len(starts) == 1:
            start = starts.pop()
            return concept, start, reported(filing.facts, concept, start, filing.report_date, unit)
    return None, None, None


def _summed_over_one_axis(filing, day: str, unit: str) -> dict:
    """Lines given only by category, such as Honda's property leased out and not leased out.

    A split may be partial, so this stands only as a balance-sheet line, where the lines
    must still add up to their total.
    """
    splits = {}
    for f in filing.facts:
        if f.start is None and f.end == day and f.unit == unit and len(f.dimensions) == 1:
            axis, member = f.dimensions[0]
            splits.setdefault(f.concept, {}).setdefault(axis, {}).setdefault(member, set()).add(f.value)
    return {concept: sum((v for values in members.values() for v in values), _ZERO)
            for concept, axes in splits.items() if len(axes) == 1
            for members in axes.values() if all(len(values) == 1 for values in members.values())}


def figures(annual, latest, linkbases: list) -> dict:
    """SecXbrlSource.get_financials's figures: income from the annual filing, balance sheet from the latest one."""
    unit, day = total_assets_currency(latest), latest.report_date
    names = {f.concept for f in latest.facts}
    amounts = {c: v for c in names if (v := reported(latest.facts, c, None, day, unit)) is not None}
    table = tag_table()
    roles = {tag: role for tag, (role, _) in
             {**table["tags"], **table["filer_tags"].get(latest.cik, {}).get("tags", {})}.items()}
    tree = calculation_roles(linkbases)
    # A split that does not fit its total is dropped with the reading that used it.
    sheet = max((balance_sheet(tree, values, roles.__contains__)
                 for values in (amounts, {**_summed_over_one_axis(latest, day, unit), **amounts})),
                key=lambda s: len(s.assets) + len(s.liabilities))
    concept, start, revenue = _fiscal_year(annual, unit)
    end = annual.report_date if start else None
    parts = [debt_of(sheet, roles, amounts), deposits_of(sheet, roles), tangible_of(sheet, roles)]
    ranges = {name: r for part in parts for name, r in part.pop("ranges", {}).items()}
    found = {name: value for part in parts for name, value in part.items()}
    where = f"IFRS figures read from SEC {latest.form} {latest.accession} (balance sheet)"
    if concept:
        where += f" and {annual.form} {annual.accession} (income; revenue {concept})"
    return {
        "statement_currency": unit,
        "total_income": revenue,
        "total_assets": amounts.get(ASSETS),
        "shares_outstanding": None,
        "interest_income_detail": _interest(
            lambda tag: reported(annual.facts, tag, start, end, unit), start, end) if start else None,
        "as_of": f"balance sheet {day}" + (f"; income FY {start} to {end}" if start else ""),
        "balance_sheet_date": day,
        "income_period_end": end,
        **dict.fromkeys(("tangible_assets", "interest_bearing_debt", "finance_leases", "cash_equivalents",
                         "interest_bearing_securities", "debt_problem", "securities_problem")),
        **found,
        "debt_notes": [where, *found["debt_notes"]],
        # Where a figure that is unknown provably lies: (low, high, why), by input name.
        "ranges": ranges,
    }
