"""Annual reports a successor registrant's predecessor filed (sharia_screener/data/predecessors.json).

The link is cited by hand from the successor's Rule 12g-3 filing. The figures must agree
too: the predecessor's facts are used only when the successor's own filing gives the same
total assets for the predecessor's last fiscal year end, so both describe one business.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

DATA = Path(__file__).resolve().parent.parent / "data" / "predecessors.json"


@dataclass(frozen=True)
class Predecessor:
    cik: str
    name: str
    effective: str
    accession: str
    source: str


@lru_cache(maxsize=1)
def _successors() -> dict:
    return {
        cik: Predecessor(e["predecessor"], e["predecessor_name"], e["effective"], e["accession"], e["source"])
        for cik, e in json.loads(DATA.read_text(encoding="utf-8"))["successors"].items()
    }


def predecessor_of(cik: str) -> Optional[Predecessor]:
    return _successors().get(cik)


def _assets(payload: dict, annual_forms=None) -> dict:
    entries = payload.get("facts", {}).get("us-gaap", {}).get("Assets", {}).get("units", {}).get("USD", [])
    by_date = {}
    for e in entries:
        if annual_forms is None or e.get("form") in annual_forms:
            by_date.setdefault(e["end"], set()).add(Decimal(str(e["val"])))
    return by_date


def with_predecessor(payload: dict, earlier: dict, link: Predecessor, annual_forms: set) -> dict:
    """The successor's companyfacts with those its predecessor filed before the reorganisation.

    Unchanged but for a note when the two do not agree on the last fiscal year end's assets.
    """
    year_ends = _assets(earlier, annual_forms)
    last = max(year_ends, default=None)
    same = last is not None and len(year_ends[last]) == 1 and _assets(payload).get(last) == year_ends[last]
    who = f"{link.name} (CIK {int(link.cik)})"
    if not same:
        return {**payload, "filer_notes": payload.get("filer_notes", []) + [
            f"annual reports of the predecessor {who} are not used: this registrant's filings do not "
            f"repeat its total assets of {last}"
        ]}
    facts = {taxonomy: dict(tags) for taxonomy, tags in payload["facts"].items()}
    for taxonomy, tags in earlier["facts"].items():
        for tag, body in tags.items():
            units = dict(facts.setdefault(taxonomy, {}).get(tag, {}).get("units", {}))
            for unit, entries in body["units"].items():
                units[unit] = units.get(unit, []) + [e for e in entries if e.get("filed", "") < link.effective]
            facts[taxonomy][tag] = {**body, "units": units}
    return {**payload, "facts": facts, "filer_notes": payload.get("filer_notes", []) + [
        f"annual figures are from the 10-K of the predecessor registrant {who}; the successor's filing "
        f"{link.accession} names it under Rule 12g-3, and both report total assets of "
        f"{next(iter(year_ends[last]))} on {last}"
    ]}
