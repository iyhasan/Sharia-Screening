"""Curated economic weights of multi-class issuers' share classes (sharia_screener/data/share_classes.json).

No SEC data set gives a class's dividend and liquidation rights as a number, so each
weight is read from the issuer's 10-K by hand and cited there.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

DATA = Path(__file__).resolve().parent.parent / "data" / "share_classes.json"


@dataclass(frozen=True)
class IssuerClasses:
    cik: str
    weights: dict  # member -> Decimal
    tickers: dict  # ticker -> member
    not_classes: frozenset
    aliases: dict  # another member name a filing uses -> the member in weights
    accession: str  # the 10-K the weights were checked against
    source: str


@lru_cache(maxsize=1)
def _issuers() -> dict:
    issuers = json.loads(DATA.read_text(encoding="utf-8"))["issuers"]
    return {
        cik: IssuerClasses(
            cik=cik,
            weights={m: Decimal(c["weight"]) for m, c in entry["classes"].items()},
            tickers={t.upper(): m for m, c in entry["classes"].items() for t in c["tickers"]},
            not_classes=frozenset(entry["not_classes"]),
            aliases={m: a["class"] for m, a in entry.get("aliases", {}).items()},
            accession=entry["accession"],
            source=entry["source"],
        )
        for cik, entry in issuers.items()
    }


def issuer_classes(cik: str) -> Optional[IssuerClasses]:
    return _issuers().get(cik)


def with_listed_classes(filing, issuer: Optional[IssuerClasses]):
    """The filing with each alias of a share class renamed to the member the weights are listed under."""
    if issuer is None or not issuer.aliases:
        return filing
    return replace(filing, facts=tuple(
        replace(f, dimensions=tuple((axis, issuer.aliases.get(member, member)) for axis, member in f.dimensions))
        for f in filing.facts
    ))
