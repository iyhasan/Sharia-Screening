"""Curated economic weights of multi-class issuers' share classes (sharia_screener/data/share_classes.json).

No SEC data set gives a class's dividend and liquidation rights as a number, so each
weight is read from the issuer's 10-K by hand and cited there. The one case a filing
settles by itself is classes with the same rights to profit (`equal_classes`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from functools import lru_cache
from itertools import combinations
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


_EARNINGS = {f"us-gaap:EarningsPerShare{k}" for k in ("Basic", "BasicAndDiluted")}
_AVERAGES = {"us-gaap:WeightedAverageNumberOfSharesOutstandingBasic",
             "us-gaap:WeightedAverageNumberOfShareOutstandingBasicAndDiluted"}
_COVER = "dei:EntityCommonStockSharesOutstanding"
_BALANCE = "us-gaap:CommonStockSharesOutstanding"
_CLASS = "us-gaap:StatementClassOfStockAxis"
_SAME, _APART, _ROUNDING, _TRIVIAL = (Decimal(x) for x in ("0.05", "0.10", "0.005", "0.01"))


def equal_classes(filing, ticker: str) -> Optional[IssuerClasses]:
    """Every class at weight 1, where the annual report shows they share its profit equally.

    US GAAP (ASC 260-10-45-60) has a company whose classes differ in their rights to profit
    report earnings per share for each. So one figure for the year, divided by the shares of
    all the classes, shows equal rights. One divided by only some of them (an Up-C's class B
    has no right to the profit) does not, and neither does a count that could be either.
    """
    # A set: some filers repeat the same count on the cover (Madison Square Garden Sports).
    by_class = {f for f in filing.facts if f.concept == _COVER and f.start is None
                and len(f.dimensions) == 1 and f.dimensions[0][0] == _CLASS}
    cover = {f.dimensions[0][1]: f.value for f in by_class}
    if len(cover) < 2 or len(by_class) != len(cover) or any("preferred" in m.lower() for m in cover):
        return None
    year = [f for f in filing.facts if f.start and f.end == filing.report_date
            and 350 <= (date.fromisoformat(f.end) - date.fromisoformat(f.start)).days <= 380
            and all(axis == _CLASS for axis, _ in f.dimensions)]
    earnings = {f.value for f in year if f.concept in _EARNINGS}
    averages = {f.value for f in year if f.concept in _AVERAGES and not f.dimensions}
    per_class = {(f.dimensions[0][1], f.value) for f in year if f.concept in _AVERAGES and f.dimensions}
    averages = averages or {value for _, value in per_class}
    if len(earnings) != 1 or len(averages) != 1:
        return None
    average = averages.pop()
    # The filing may show the classes its average is made of (Telephone and Data Systems).
    adds_up = len(per_class) == len(cover) and {m for m, _ in per_class} == set(cover) and (
        sum(value for _, value in per_class) == average)
    if per_class and not adds_up and {value for _, value in per_class} != {average}:
        return None
    if not adds_up and not _shared_by_all(filing, cover, average):
        return None
    return IssuerClasses(
        cik=filing.cik, weights={m: Decimal("1") for m in cover}, tickers={ticker.upper(): _traded(filing, ticker, cover)},
        not_classes=frozenset(), aliases={}, accession=filing.accession,
        source=f"{filing.form} {filing.accession} gives one earnings per share for the year, over the shares of "
               f"all {len(cover)} classes, so each share has the same right to the profit")


def _shared_by_all(filing, cover: dict, average: Decimal) -> bool:
    total = sum(cover.values())
    parts = [set(c) for n in range(1, len(cover)) for c in combinations(cover, n)]
    # Leaving out a class this small changes neither the average nor the market cap noticeably.
    parts = [c for c in parts if sum(cover[m] for m in c) < total * (1 - _TRIVIAL)]
    if abs(average - total) <= average * _SAME and all(
            abs(average - sum(cover[m] for m in c)) > average * _APART for c in parts):
        return True
    # A small class: the year's average lies between the counts at the year's two ends.
    ends = {}
    for f in filing.facts:
        if f.concept == _BALANCE and f.start is None and len(f.dimensions) == 1 and f.dimensions[0][1] in cover:
            ends.setdefault(f.end, {})[f.dimensions[0][1]] = f.value
    ends = [c for _, c in sorted(ends.items())[-2:] if set(c) == set(cover)]

    def holds(classes):
        sums = [sum(c[m] for m in classes) for c in ends]
        return min(sums) * (1 - _ROUNDING) <= average <= max(sums) * (1 + _ROUNDING)
    return len(ends) == 2 and holds(cover) and not any(holds(c) for c in parts)


def _traded(filing, ticker: str, cover: dict) -> str:
    """The class the ticker trades, by the cover page's title. All weigh the same, so it only names it."""
    plain = ticker.upper().replace("-", ".")
    titles = [item.title.lower() for item in filing.listings if item.symbol == plain]
    for member in sorted(cover):
        letter = re.search(r"Class([A-Z])(?:Member|Common)", member)
        if letter and any(f"class {letter[1].lower()} " in t + " " for t in titles):
            return member
    plain_stock = [m for m in cover if not re.search(r"Class[A-Z](?:Member|Common)", m)]
    return plain_stock[0] if len(plain_stock) == 1 else max(cover, key=cover.get)
