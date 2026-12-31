"""The balance sheet's own lines, from a filing's calculation linkbase.

The linkbase says which lines add up to which total, the filer's own tags included, so a
borrowing under a tag this screener does not know is seen instead of silently left out.
Lines are returned only when they add up to total assets or total liabilities.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

_LINK = "{http://www.xbrl.org/2003/linkbase}"
_XLINK = "{http://www.w3.org/1999/xlink}"
ASSETS = "ifrs-full:Assets"
LIABILITIES = "ifrs-full:Liabilities"
EQUITY = "ifrs-full:Equity"
OWNERS_EQUITY = "ifrs-full:EquityAttributableToOwnersOfParent"
MINORITY = "ifrs-full:NoncontrollingInterests"
NET_ASSETS = "ifrs-full:NetAssetsLiabilities"
_EQUITY_SIDE = {EQUITY, MINORITY, OWNERS_EQUITY}
_WITH_EQUITY = {"ifrs-full:EquityAndLiabilities", NET_ASSETS}


@dataclass(frozen=True)
class StatementLine:
    concept: str
    value: Decimal  # signed as it adds into the total


@dataclass(frozen=True)
class BalanceSheet:
    assets: tuple
    liabilities: tuple
    unit: Decimal = Decimal("1")  # what the statement is rounded to
    problem: Optional[str] = None


def _concept(href: str) -> str:
    return href.split("#")[-1].replace("_", ":", 1)


def calculation_roles(xml_texts: list) -> dict:
    """{role: {parent: [(child, weight), ...]}} from linkbase files or schemas that embed one."""
    roles = {}
    for text in xml_texts:
        for link in ET.fromstring(text).iter(_LINK + "calculationLink"):
            names = {loc.get(_XLINK + "label"): _concept(loc.get(_XLINK + "href"))
                     for loc in link.iter(_LINK + "loc")}
            tree = roles.setdefault(link.get(_XLINK + "role"), {})
            for arc in link.iter(_LINK + "calculationArc"):
                child = (names[arc.get(_XLINK + "to")], Decimal(arc.get("weight", "1")))
                children = tree.setdefault(names[arc.get(_XLINK + "from")], [])
                if child not in children:
                    children.append(child)
    return roles


def reported(facts, concept: str, start: Optional[str], end: str, unit: str) -> Optional[Decimal]:
    """A concept's undimensioned value for one period; None when absent or in conflict.

    A filing may give one figure exactly and again rounded in a table (GSK's equity,
    15,956 and 16.0bn): the finest stands when every other rounds to it.
    """
    values = {f.value for f in facts if f.concept == concept and not f.dimensions
              and f.start == start and f.end == end and f.unit == unit}
    if not values:
        return None
    finest = min(values, key=lambda v: _unit([v]) if v else Decimal("0"))
    return finest if all(abs(v - finest) <= _unit([v]) / 2 for v in values if v != finest) else None


def _unit(values: list) -> Decimal:
    """The unit the statement is rounded to (e.g. a million), read off its figures."""
    whole = [int(abs(v)) for v in values if v and v == v.to_integral_value()]
    if not whole or len(whole) != len([v for v in values if v]):
        return Decimal("1")
    unit = 1
    while all(v % (unit * 10) == 0 for v in whole):
        unit *= 10
    return Decimal(unit)


def adds_up(values: list, total: Decimal, unit: Decimal) -> bool:
    """Whether lines rounded to `unit` sum to a rounded total: each may be off by half a unit."""
    return abs(sum(values, Decimal("0")) - total) <= unit * (len(values) + 1) / 2


class _Tree:
    def __init__(self, tree: dict, amounts: dict, known):
        self.tree, self.amounts, self.known = tree, amounts, known
        # Read off the whole statement: a few figures could all be round by chance.
        nodes = {n for parent, children in tree.items() for n in (parent, *(c for c, _ in children))}
        self.unit = _unit([amounts[n] for n in nodes if n in amounts])

    def lines(self, node: str, weight: Decimal, seen: set) -> list:
        """The node's lines: down to tags the table knows, or the smallest that add up to it."""
        if node in seen or node in _EQUITY_SIDE:
            return []
        seen.add(node)
        value = self.amounts.get(node)
        children = self.tree.get(node, [])
        if children and not (value is not None and self.known(node)):
            below = [line for child, w in children for line in self.lines(child, weight * w, seen)]
            if value is None or node in _WITH_EQUITY or adds_up([line.value * weight for line in below], value, self.unit):
                return below
        return [] if value is None else [StatementLine(node, value * weight)]


def balance_sheet(roles: dict, amounts: dict, known) -> BalanceSheet:
    """The lines under total assets and total liabilities; `known(concept)` stops the descent.

    amounts holds each concept's undimensioned value at the balance-sheet date.
    """
    total, equity = amounts.get(ASSETS), amounts.get(EQUITY, amounts.get(OWNERS_EQUITY))
    if total is None or equity is None:
        return BalanceSheet((), (), problem="no total assets and total equity at the balance-sheet date")
    found = []
    for tree in roles.values():
        if ASSETS not in tree:
            continue
        reader = _Tree(tree, amounts, known)
        seen = set()
        assets = reader.lines(ASSETS, Decimal("1"), seen)
        inside = {child for children in tree.values() for child, _ in children}
        liabilities = []
        for root in [r for r in tree if r not in inside and r not in seen]:
            # Net assets are assets less liabilities: the sign there is not the line's own.
            tops = [c for c, _ in tree[root]] if root == NET_ASSETS else [root]
            for top in tops:
                liabilities += reader.lines(top, Decimal("1"), seen)
        owed = {total - equity}
        if amounts.get(MINORITY) is not None:
            owed.add(total - equity - amounts[MINORITY])
        if amounts.get(LIABILITIES) is not None:
            owed = {o for o in owed if adds_up([amounts[LIABILITIES]], o, reader.unit)}
        split = all(line.concept not in (ASSETS, LIABILITIES) for line in assets + liabilities)
        if (split and adds_up([line.value for line in assets], total, reader.unit)
                and any(adds_up([line.value for line in liabilities], o, reader.unit) for o in owed)):
            found.append(BalanceSheet(tuple(assets), tuple(liabilities), reader.unit))
    if not found:
        return BalanceSheet((), (), problem="the filing gives no list of balance-sheet lines that adds up to its totals")
    return max(found, key=lambda s: len(s.assets) + len(s.liabilities))
