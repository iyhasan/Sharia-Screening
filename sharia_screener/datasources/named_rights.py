"""Patents, brands, licenses and software on a balance sheet, for tangible_scope=physical_and_named_rights.

The filing's note splits its intangible assets by kind. Kinds that name such a right are certain
to count, customer relationships never do, and the rest only raise the highest possible figure.
"""
from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sharia_screener.datasources.statement_lines import reported
from sharia_screener.models import FigureRange

DATA = Path(__file__).resolve().parent.parent / "data" / "named_rights.json"
KIND_AXES = {"us-gaap:FiniteLivedIntangibleAssetsByMajorClassAxis",
             "us-gaap:IndefiniteLivedIntangibleAssetsByMajorClassAxis"}
TOTAL = "us-gaap:IntangibleAssetsNetExcludingGoodwill"
FINITE = "us-gaap:FiniteLivedIntangibleAssetsNet"
INDEFINITE = "us-gaap:IndefiniteLivedIntangibleAssetsExcludingGoodwill"
BOOK_VALUES = (TOTAL, FINITE, INDEFINITE)
ZERO = Decimal("0")


@lru_cache(maxsize=1)
def _words() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def kind_of(member: str) -> str:
    """"rights", "not_rights" or "in_doubt", from the member's own words."""
    name = member.partition(":")[2].lower()
    right, not_right, doubt = (any(w in name for w in _words()[k]) for k in ("rights", "not_rights", "in_doubt"))
    if not_right:
        return "in_doubt" if right else "not_rights"
    return "rights" if right and not doubt else "in_doubt"


def _unknown(why: str) -> FigureRange:
    return FigureRange(ZERO, None, why)


def named_rights(filing) -> FigureRange:
    """What the named rights in the filing's balance sheet are worth: exact when both ends agree."""
    source, on = f"SEC {filing.form} {filing.accession}", filing.report_date
    here = [f for f in filing.facts if f.end == on and f.start is None and "IntangibleAssets" in f.concept
            and "Deferred" not in f.concept]
    if not here:
        return FigureRange(ZERO, ZERO, f"{source} reports no intangible assets, so none are counted")
    # One currency only: a second one is a translation for convenience.
    if len({f.unit for f in here if f.concept in BOOK_VALUES}) > 1:
        return _unknown(f"{source} gives intangible assets in several currencies")
    unit = next((f.unit for f in here if f.concept in BOOK_VALUES), None)
    whole = {c: reported([f for f in here if f.concept == c and not f.dimensions], c, None, on, unit)
             for c in BOOK_VALUES}
    kinds = {}
    for concept in BOOK_VALUES:
        members = {f.dimensions[0][1] for f in here
                   if f.concept == concept and len(f.dimensions) == 1 and f.dimensions[0][0] in KIND_AXES}
        for member in members:
            facts = [f for f in here if f.concept == concept and len(f.dimensions) == 1 and f.dimensions[0][1] == member]
            value = min(f.value for f in facts)
            kinds.setdefault(concept, {})[member] = value
    for concept, values in kinds.items():
        # Kinds that overlap would be counted twice.
        limit = whole[concept] if whole[concept] is not None else whole[TOTAL]
        if any(v < 0 for v in values.values()) or limit is None or sum(values.values()) > limit:
            return _unknown(f"{source}: the kinds of intangible assets do not fit their total")
    total = whole[TOTAL]
    if total is None and whole[FINITE] is not None and (
            whole[INDEFINITE] is not None or not any("Indefinite" in f.concept for f in here)):
        total = whole[FINITE] + (whole[INDEFINITE] or ZERO)
    # The two kinds of life are separate assets; figures on the combined total are the same ones again.
    split = [kinds[c] for c in (FINITE, INDEFINITE) if c in kinds] or [kinds.get(TOTAL, {})]

    def added(kind):
        return sum((v for values in split for m, v in values.items() if kind_of(m) == kind), ZERO)

    low, never = added("rights"), added("not_rights")
    if total is None:
        return FigureRange(low, None, f"at least {low} of named rights in {source}, which gives no total")
    if low + never > total:
        return _unknown(f"{source}: the kinds of intangible assets do not fit their total")
    return FigureRange(low, total - never, (
        f"named rights of {low} in {source}, up to {total - never} with kinds that are in doubt; "
        f"customer relationships and the like {never} and goodwill are left out"))
