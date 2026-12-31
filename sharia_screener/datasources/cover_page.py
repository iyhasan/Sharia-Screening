"""The securities an annual report's cover page registers; they are texts, which carry no unit."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

_COVER_FACT = re.compile(
    r"<dei:(TradingSymbol|Security12bTitle|EntityListingDepositoryReceiptRatio)\b[^>]*?"
    r'contextRef="([^"]+)"[^>]*>([^<]*)<')


@dataclass(frozen=True)
class Listing:
    symbol: str
    title: str
    ratio: Optional[Decimal]  # the cover page's own ratio fact


def listings(instance_xml: str) -> tuple:
    """The cover page's registered securities, from a filing's XBRL instance."""
    rows = {}
    for tag, context, text in _COVER_FACT.findall(instance_xml):
        # The extracted instance escapes the inline document's own entities once more.
        rows.setdefault(context, {})[tag] = " ".join(html.unescape(html.unescape(text)).split())
    return tuple(
        Listing(row["TradingSymbol"].upper(), row.get("Security12bTitle", ""),
                Decimal(row["EntityListingDepositoryReceiptRatio"])
                if row.get("EntityListingDepositoryReceiptRatio") else None)
        for row in rows.values() if row.get("TradingSymbol"))
