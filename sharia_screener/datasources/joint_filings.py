"""The listed company's own figures in a report that it files together with its subsidiary.

Cinemark Holdings and Cinemark USA file one report and label both balance sheets with the
company's name, so neither stands for the whole report. The cover page says which is which.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import replace
from typing import Optional

ENTITY_AXIS = "dei:LegalEntityAxis"
COVER_SHARES = "dei:EntityCommonStockSharesOutstanding"
_TOTALS = {"us-gaap:Assets", "us-gaap:LiabilitiesAndStockholdersEquity"}
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_MEMBER = "{http://xbrl.org/2006/xbrldi}explicitMember"


def _cover_texts(root: ET.Element, tag: str) -> set:
    """The cover page's texts under one name, each with the company it is labelled with, if any."""
    companies = {
        ctx.get("id"): next(((m.text or "").strip() for m in ctx.iter(_MEMBER) if m.get("dimension") == ENTITY_AXIS), None)
        for ctx in root.iter(_XBRLI + "context")}
    return {((e.text or "").strip(), companies.get(e.get("contextRef")))
            for e in root if e.tag.endswith("}" + tag) and (e.text or "").strip()}


def _listed_member(facts: list, text: str, cik: str, members: set) -> Optional[str]:
    """Which of the balance sheets' labels is the company with this number, or None if there is any doubt.

    The number and the ticker without a label are the filing company's. Its label is the only one
    with a ticker, and the same ticker. A cover page that labels no ticker must instead give the
    company's share count without a label, and label one for every other company with a balance sheet.
    """
    root = ET.fromstring(text)
    numbers = {number.lstrip("0") for number, company in _cover_texts(root, "EntityCentralIndexKey") if company is None}
    symbols = _cover_texts(root, "TradingSymbol")
    own = {symbol for symbol, company in symbols if company is None}
    if numbers != {cik.lstrip("0")} or len(own) != 1:
        return None
    labelled = {pair for pair in symbols if pair[1] is not None}
    if labelled:
        symbol, member = next(iter(labelled))
        return member if len(labelled) == 1 and {symbol} == own else None
    counted = {f.dims().get(ENTITY_AXIS) for f in facts if f.concept == COVER_SHARES}
    rest = members - counted
    return rest.pop() if None in counted and len(rest) == 1 and len(members) > 1 else None


def own_facts(facts: list, text: str, cik: str, report_date: str) -> list:
    """The facts, with the listed company's label taken off when no balance sheet is without one."""
    totals = {f.dimensions for f in facts if f.concept in _TOTALS and f.end == report_date}
    members = {dims[0][1] for dims in totals if len(dims) == 1 and dims[0][0] == ENTITY_AXIS}
    if () in totals or not members:
        return facts
    label = (ENTITY_AXIS, _listed_member(facts, text, cik, members))
    if (label,) not in totals:
        return facts
    # A figure the report also gives without a label keeps its own, so the two are never mixed.
    taken = {(f.concept, f.unit, f.start, f.end, f.dimensions) for f in facts}
    own = []
    for fact in facts:
        rest = tuple(d for d in fact.dimensions if d != label)
        clash = (fact.concept, fact.unit, fact.start, fact.end, rest) in taken
        own.append(fact if clash else replace(fact, dimensions=rest))
    return own
