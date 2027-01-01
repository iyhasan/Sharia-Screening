"""Prices of insiders' own trades, from SEC Form 4, filed within two business days of the trade.

Used only for a day on or after which the SEC's market data has no close. A form reports private
sales under the same codes as market ones, so the caller compares the price with a real close.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError

_ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{name}"
# Trades in the last days before the date are filed just after it.
_FILED_WITHIN = timedelta(days=10)
_BOUGHT_OR_SOLD = ("P", "S")
_COMMON = re.compile(r"\b(common|ordinary)\b", re.I)
_NOT_COMMON = re.compile(r"prefer|warrant|option|convertible|\bnotes?\b", re.I)


@dataclass(frozen=True)
class InsiderPrice:
    day: date
    price: Decimal
    accession: str


def _text(node, path: str) -> str:
    return (node.findtext(path) or "").strip()


def _trades(body: bytes, symbols: set) -> dict:
    """{day: [(shares, price)]} of the common stock bought or sold, when the form is about this ticker."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise UpstreamDataError("an SEC Form 4 could not be read") from exc
    if _text(root, "issuer/issuerTradingSymbol").upper() not in symbols:
        return {}
    found: dict = {}
    for t in root.iterfind("nonDerivativeTable/nonDerivativeTransaction"):
        title = _text(t, "securityTitle/value")
        if (_text(t, "transactionCoding/transactionCode") not in _BOUGHT_OR_SOLD
                or not _COMMON.search(title) or _NOT_COMMON.search(title)):
            continue
        try:
            day = date.fromisoformat(_text(t, "transactionDate/value")[:10])
            shares = Decimal(_text(t, "transactionAmounts/transactionShares/value"))
            price = Decimal(_text(t, "transactionAmounts/transactionPricePerShare/value"))
        except (ValueError, InvalidOperation):
            continue  # a price given only in a footnote
        if shares > 0 and price > 0:
            found.setdefault(day, []).append((shares, price))
    return found


def newest_trade(sec, ticker: str, symbols: set, after: date, day: date) -> Optional[InsiderPrice]:
    """The average price of insiders' trades on the newest day in (after, day]; None when there are none."""
    cik = sec._get_cik(ticker)
    if not cik:
        return None
    company = sec._fetch_json(sec.SUBMISSIONS_URL.format(cik=cik))
    if len(company.get("tickers") or []) != 1:
        return None  # the form names the issuer's main symbol whichever class was traded
    recent = company["filings"]["recent"]
    forms = sorted(((filed, accession, document) for form, filed, reported, accession, document in zip(
        recent["form"], recent["filingDate"], recent["reportDate"], recent["accessionNumber"], recent["primaryDocument"])
        if form == "4" and after.isoformat() < filed <= (day + _FILED_WITHIN).isoformat()
        and reported <= day.isoformat()), reverse=True)
    best, trades, accession = None, [], ""
    for filed, number, document in forms:
        if best and filed < best.isoformat():
            break  # a form cannot report a trade made after it was filed
        url = _ARCHIVE.format(cik=int(cik), accession=number.replace("-", ""), name=document.rsplit("/", 1)[-1])
        for on, made in _trades(sec._fetch_bytes(url), symbols).items():
            if not after < on <= day or (best and on < best):
                continue
            if on != best:
                best, trades, accession = on, [], number
            trades += made
    if best is None:
        return None
    price = sum(s * p for s, p in trades) / sum(s for s, _ in trades)
    return InsiderPrice(best, price.quantize(Decimal("0.0001")), accession)
