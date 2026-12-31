"""Cited figures from a filing's own XBRL that companyfacts leaves out (sharia_screener/data/filed_figures.json).

Every entry names exact concepts, dimensions and the filing they were read in. A fact with
other dimensions (a segment, a subsidiary) or another period is never taken in its place.
"""
from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sharia_screener.datasources.sec_filing_source import Filing

DATA = Path(__file__).resolve().parent.parent / "data" / "filed_figures.json"


class NotFiled(Exception):
    """The entry's facts do not give the figure in this filing; the message says why."""


@lru_cache(maxsize=1)
def _issuers() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))["issuers"]


def entry_for(cik: str, figure: str) -> Optional[dict]:
    return _issuers().get(cik, {}).get("figures", {}).get(figure)


def _fact(filing: Filing, ref: dict, start: Optional[str], end: str) -> Decimal:
    dimensions = tuple(sorted(ref.get("dimensions", {}).items()))
    values = {f.value for f in filing.facts
              if (f.concept, f.unit, f.start, f.end, f.dimensions) == (ref["concept"], "USD", start, end, dimensions)}
    if len(values) != 1:
        raise NotFiled(f"{'differing figures' if values else 'no figure'} for {describe(ref)}")
    return values.pop()


def _sum(filing: Filing, spec: dict, start: Optional[str], end: str) -> Decimal:
    plus = sum((_fact(filing, r, start, end) for r in spec["add"]), Decimal("0"))
    return plus - sum((_fact(filing, r, start, end) for r in spec.get("subtract", [])), Decimal("0"))


def describe(ref: dict) -> str:
    where = ", ".join(member.split(":")[-1] for member in ref.get("dimensions", {}).values())
    return ref["concept"] + (f" [{where}]" if where else "")


def label(entry: dict) -> str:
    return " + ".join(describe(r) for r in entry["add"]) + "".join(
        f" - {describe(r)}" for r in entry.get("subtract", []))


def read(filing: Filing, entry: dict, start: Optional[str], end: str) -> Decimal:
    """The entry's figure for one period (start None: an instant); NotFiled when a fact or a check fails."""
    for check in entry.get("checks", []):
        total, parts = _fact(filing, check["total"], start, end), _sum(filing, check, start, end)
        if total != parts:
            raise NotFiled(f"{describe(check['total'])} {total} is not {label(check)} ({parts})")
    value = _sum(filing, entry, start, end)
    if value < 0:
        raise NotFiled(f"{label(entry)} is negative ({value})")
    return value
