"""How many of a foreign company's shares one US-listed security stands for.

Yahoo's price is per listed security, and an American depositary share (ADS) may stand
for 20 ordinary shares or for half of one, so an ordinary count times that price is wrong
by the ratio. The ratio is only ever a filed one: the cover page's own fact or wording, or
a sentence of the annual report cited in data/depositary_receipts.json.
docs/ESTIMATES.md section 7.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sharia_screener.datasources.sec_filing_source import CLASS_AXIS, COVER_SHARES, Filing

_FILE = Path(__file__).parent.parent / "data" / "depositary_receipts.json"
_WORDS = {"one half of one": "0.5", "one-half of one": "0.5", "one": "1", "two": "2", "three": "3", "four": "4",
          "five": "5", "six": "6", "eight": "8", "ten": "10", "twenty": "20"}
_REPRESENTS = re.compile(
    r"represent(?:ing|s|ed ?by)?\s+(" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r"|\d+(?:\.\d+)?)\b", re.I)
_CLASS_AXES = {CLASS_AXIS, "ifrs-full:ClassesOfShareCapitalAxis"}
_ORDINARY = "ifrs-full:OrdinarySharesMember"
# Members that are part of the ordinary count (the shares held as ADSs), or no part of ordinary equity.
_RECEIPTS = re.compile(r"^(Adr|ADS|AmericanDepositar?o?ry.*)Member$")
_PREFERENCE = re.compile(r"Prefer(ence|red)")
_OUTSTANDING = "ifrs-full:NumberOfSharesOutstanding"
TREASURY_LIMIT = Decimal("0.10")


@dataclass(frozen=True)
class Shares:
    """Ordinary shares, or None with the reason."""
    count: Optional[Decimal]
    as_of: Optional[str] = None
    notes: list = field(default_factory=list)
    problem: Optional[str] = None


@lru_cache(maxsize=1)
def _table() -> dict:
    return json.loads(_FILE.read_text())


def shares_per_listed(filing: Filing, ticker: str) -> tuple:
    """(ordinary shares one listed security stands for, where that is filed), or (None, why not)."""
    where = f"SEC {filing.form} {filing.accession}"
    found = {}
    entry = _table()["receipts"].get(filing.cik)
    if entry:
        found[Decimal(entry["shares_per_receipt"])] = f"SEC filing {entry['accession']}, {entry['source']}"
    rows = [row for row in filing.listings if row.symbol == ticker.upper()]
    receipts = [row for row in rows if re.search("deposit[ao]ry", row.title, re.I)]
    for row in receipts or rows:
        named = _REPRESENTS.search(row.title)
        if row.ratio is not None:
            found.setdefault(row.ratio, f"{where} cover page, depositary receipt ratio")
        if named:
            number = named.group(1).lower()
            found.setdefault(Decimal(_WORDS.get(number, number)), f"{where} cover page, '{row.title}'")
    if len(found) > 1:
        return None, f"the filed ratios of shares to one {ticker.upper()} differ: {', '.join(map(str, sorted(found)))}"
    if found:
        return next(iter(found.items()))
    if receipts:
        return None, (f"{where} says {ticker.upper()} is a depositary share but its cover page does not say of how "
                      "many shares, and no filed ratio is on file (sharia_screener/data/depositary_receipts.json)")
    if rows:
        return Decimal("1"), f"{where} cover page lists the shares themselves, '{rows[0].title}'"
    return None, f"{where} cover page does not list {ticker.upper()}"


def _in_ordinary_terms(filing: Filing, counts: dict) -> tuple:
    """Per-class counts summed by each class's rights, or None with the reason."""
    entry = _table()["classes"].get(filing.cik, {})
    rights = {m: Decimal(v) for m, v in entry.get("per_share_rights", {}).items()} or {_ORDINARY: Decimal("1")}
    total, notes = Decimal("0"), []
    for member, count in sorted(counts.items()):
        name = member.split(":")[-1]
        if member in rights:
            total += count * rights[member]
            notes.append(f"{member} {count} at {rights[member]} of an ordinary share's rights"
                         + (f" ({entry['source']}, SEC filing {entry['accession']})" if entry else ""))
        elif _RECEIPTS.match(name):
            notes.append(f"{member} {count} are ordinary shares held as depositary shares, already counted")
        elif _PREFERENCE.search(name):
            notes.append(f"{member} {count} left out: preference shares are not ordinary equity")
        else:
            return None, [], f"no economic rights on file for {member} (sharia_screener/data/depositary_receipts.json)"
    if not total:
        return None, [], "no ordinary share count among the classes"
    return total, notes, None


def ordinary_shares(filing: Filing, on: str) -> Shares:
    """Ordinary shares outstanding on one date: the cover page's count, or the statements' own if lower.

    A foreign filer's cover count is dated at the balance sheet and may include treasury
    shares (BP, Novo Nordisk), which would overstate the market cap. A figure far below the
    cover's is not the same shares less treasury shares: TSMC's notes also give, with no
    class named, the shares its depositary receipts stand for.
    """
    facts = [f for f in filing.facts if f.unit == "shares" and f.start is None and f.end == on]
    # A second registrant's own count: a subsidiary's (TransCanada PipeLines) or a twin company's (Rio Tinto Limited).
    cover = [f for f in facts if f.concept == COVER_SHARES and "dei:LegalEntityAxis" not in f.dims()]
    where = f"SEC {filing.form} {filing.accession}"
    found, notes = {}, []
    totals = {f.value for f in cover if not f.dimensions}
    if len(totals) > 1:
        return Shares(None, problem=f"differing cover-page share counts in {where}")
    if totals:
        found["cover page"] = totals.pop()
    elif cover:
        by_class = [f for f in cover if len(f.dimensions) == 1 and f.dimensions[0][0] in _CLASS_AXES]
        if len(by_class) != len(cover):
            return Shares(None, problem=f"cover-page share counts carry other dimensions in {where}")
        total, notes, problem = _in_ordinary_terms(filing, {f.dimensions[0][1]: f.value for f in by_class})
        if problem:
            return Shares(None, problem=f"{problem}, in {where}")
        found["cover page"] = total
    statement = {f.value for f in facts if f.concept == _OUTSTANDING and not f.dimensions}
    if not statement:
        single = {_ORDINARY, "ifrs-full:IssuedCapitalMember"}
        statement = {f.value for f in facts if f.concept == _OUTSTANDING and len(f.dimensions) == 1
                     and f.dimensions[0][1] in single}
    if "cover page" in found:
        statement = {n for n in statement if n >= found["cover page"] * (1 - TREASURY_LIMIT)}
    if statement:
        found["notes, shares outstanding"] = min(statement)
    if not found:
        return Shares(None, problem=f"no share count dated {on} in {where}")
    place = min(found, key=found.get)
    return Shares(found[place], on, [f"ordinary shares {found[place]} on {on} from {where} {place}", *notes])
