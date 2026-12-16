"""Facts from a filing's own XBRL instance, dimensions included.

companyfacts (SecXbrlSource) drops every fact that carries a dimension, such as the
per-class cover-page share counts of dual-class issuers or revenue by segment.
"""
from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError

_XBRLI = "{http://www.xbrl.org/2003/instance}"
_XBRLDI = "{http://xbrl.org/2006/xbrldi}"
_XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"


@dataclass(frozen=True)
class Fact:
    concept: str  # prefixed, e.g. "dei:EntityCommonStockSharesOutstanding"
    value: Decimal
    unit: str
    start: Optional[str]  # None for an instant
    end: str
    dimensions: tuple  # ((axis, member), ...), both prefixed

    def dims(self) -> dict:
        return dict(self.dimensions)


@dataclass(frozen=True)
class Filing:
    cik: str
    accession: str
    form: str
    report_date: str
    instance_url: str
    facts: tuple


def parse_instance(xml_text: str) -> list[Fact]:
    prefixes = {}
    root = None
    for event, item in ET.iterparse(io.StringIO(xml_text), events=("start-ns", "start")):
        if event == "start-ns":
            prefix, uri = item
            prefixes.setdefault(uri, prefix)
        elif root is None:
            root = item
    if root is None:
        raise UpstreamDataError("SEC XBRL instance is empty")

    contexts = {}
    for ctx in root.iter(_XBRLI + "context"):
        period = ctx.find(_XBRLI + "period")
        instant = period.findtext(_XBRLI + "instant")
        start = None if instant else period.findtext(_XBRLI + "startDate")
        end = (instant or period.findtext(_XBRLI + "endDate") or "").strip()
        dims = []
        for member in ctx.iter():
            if member.tag == _XBRLDI + "explicitMember":
                dims.append((member.get("dimension"), (member.text or "").strip()))
            elif member.tag == _XBRLDI + "typedMember":
                typed = next(iter(member), None)
                value = (typed.text or "").strip() if typed is not None else ""
                dims.append((member.get("dimension"), value))
        contexts[ctx.get("id")] = (start.strip() if start else None, end, tuple(sorted(dims)))

    facts = []
    for elem in root:
        unit, ctx_id = elem.get("unitRef"), elem.get("contextRef")
        # Only numeric facts carry a unit; text blocks and nil values are not figures.
        if not unit or ctx_id not in contexts or elem.get(_XSI_NIL) == "true":
            continue
        try:
            value = Decimal((elem.text or "").strip())
        except InvalidOperation:
            continue
        uri, local = elem.tag[1:].split("}", 1)
        start, end, dims = contexts[ctx_id]
        facts.append(Fact(f"{prefixes.get(uri, uri)}:{local}", value, unit, start, end, dims))
    return facts

