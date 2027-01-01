"""Price and share count of a company whose balance sheet is older than its IPO.

Before the IPO there was no market price, so the market cap is the price the public paid in
the IPO times the shares outstanding once it closed. The prospectus prints the counts twice,
with and without the underwriters' option; the report (8-K or 6-K) on the closing says which
one was true that day.
Anything the two filings do not state plainly leaves the market cap unknown.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.market_cap_history import PRICE_MAX_AGE_DAYS, ShareCount, Unknown

PROSPECTUS_FORMS = ("424B4", "424B1")
CLOSING_FORMS = ("8-K", "6-K")
# The closing is reported within four business days; the days before allow for pricing.
CLOSING_WITHIN_DAYS = 21
_NUMBER = r"\d{1,3}(?:,\d{3})+"
_KIND = r"(?:common stock|common shares|ordinary shares|shares of (?:our )?common stock)"
_AFTER = (r"to be outstanding (?:immediately )?(?:after|following|upon) (?:the )?(?:completion of )?(?:this|the) offering"
          r"(?: and (?:the )?concurrent private placement)?")
_ROW = re.compile(
    rf"(?P<classes>(?:Class [A-Z](?:,? and |, | ))*){_KIND} {_AFTER}(?: will be)? (?P<base>{_NUMBER}|\d+) (?:common |ordinary )?shares?"
    rf"(?: \(or (?P<full>{_NUMBER}) (?:common |ordinary )?shares if the underwriters exercise (?P<option>[^)]*)\))?", re.IGNORECASE)
_IPO_PRICE = re.compile(r"initial public offering price(?: per (?:common |ordinary )?share| of our [\w ]{0,30})? (?:is|of) \$ ?(\d+(?:\.\d+)?)", re.IGNORECASE)
_DEPOSITARY = re.compile(r"American Depositary Shares|\bADSs\b", re.IGNORECASE)
_CLOSED = re.compile(
    rf"\b[Oo]n (?P<day>[A-Z][a-z]+ \d{{1,2}}, \d{{4}}),(?:(?!\d{{4}}).){{0,160}}?\b(?:completed|consummated|closed) its (?:IPO|initial public offering)"
    rf"(?: \([^)]*\))* of (?:an aggregate of )?(?P<sold>{_NUMBER}) (?:Class [A-Z] )?(?:common |ordinary )?shares")
_AT_PRICE = re.compile(r"price of \$ ?(\d+(?:\.\d+)?) per (?:common |ordinary )?share", re.IGNORECASE)
_INCLUDES_OPTION = re.compile(r"includ(?:es|ing) the (?:full exercise|exercise in full) (?:by|of) the underwriters", re.IGNORECASE)
_OPTION = re.compile(rf"\badditional ({_NUMBER}) (?:common |ordinary |Class [A-Z] |shares)", re.IGNORECASE)
_IDENTICAL = re.compile(r"rights of the holders of ([^.]{0,120}?) are identical, except with respect to ([^.]{0,80})\.", re.IGNORECASE)
_NO_DIVIDEND = re.compile(r"Our ((?:Class [A-Z] common stock(?:,? and |, )?)+) (?:is|are) not entitled to receive dividends", re.IGNORECASE)
_HELD_BY_SUBSIDIARY = re.compile(r"not considered outstanding for accounting purposes while held by our wholly owned subsidiary", re.IGNORECASE)
_TO_SUBSIDIARY = re.compile(rf"contributed ({_NUMBER}) shares of our (Class [A-Z]) common stock\b[^.]{{0,300}}?, our wholly owned subsidiary", re.IGNORECASE)


@dataclass(frozen=True)
class Listing:
    day: date
    price: Decimal
    count: ShareCount
    source: str


def text_of(document: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", document))).replace("“", '"').replace("”", '"')


def _whole(number: str) -> int:
    return int(number.replace(",", ""))


def _classes(words: str) -> tuple:
    return tuple(re.findall(r"Class ([A-Z])\b", words or ""))


def _ipo_price(prospectus: str) -> Decimal:
    prices = {Decimal(p) for p in _IPO_PRICE.findall(prospectus)}
    if len(prices) != 1:
        raise Unknown("its prospectus states no single IPO price")
    return prices.pop()


def _equal_rights(prospectus: str) -> set:
    """The classes whose holders differ in votes and conversion only."""
    for names, exceptions in _IDENTICAL.findall(prospectus):
        if set(re.findall(r"[a-z]+", exceptions.lower())) <= {"voting", "conversion", "and", "rights"}:
            return set(_classes(names))
    return set()


def _rows(prospectus: str) -> dict:
    """{classes: (count, count with the option in full)}; the same row printed twice must agree."""
    found = {}
    for row in _ROW.finditer(prospectus):
        base = _whole(row["base"])
        full = _whole(row["full"]) if row["full"] and "full" in row["option"] else None
        known = found.setdefault(_classes(row["classes"]), (base, full))
        if known[0] != base or (full and known[1] and full != known[1]):
            raise Unknown("its prospectus prints two different share counts after the IPO")
        found[_classes(row["classes"])] = (base, known[1] or full)
    return found


def _shares_after(prospectus: str, with_option: bool) -> int:
    rows = _rows(prospectus)
    totals = {k: v for k, v in rows.items() if len(k) > 1}
    single = {k: v for k, v in rows.items() if len(k) <= 1}
    if not single or (() in single and len(single) > 1):
        raise Unknown("its prospectus prints no share count after the IPO that can be read")
    if with_option and not any(full for _, full in single.values()):
        raise Unknown("its prospectus prints no share count with the underwriters' option in full")
    counts = {k: (full if with_option and full else base) for k, (base, full) in single.items()}
    for names, (base, full) in totals.items():
        if {(n,) for n in names} != set(counts) or sum(counts.values()) != (full if with_option and full else base):
            raise Unknown("the classes in its prospectus do not add up to the printed total")
    if () in counts:
        if re.search(r"\bClass [B-Z] (?:common stock|common shares|ordinary shares|voting)", prospectus):
            raise Unknown("its prospectus names more than one class of shares but one count")
        return counts[()]
    counts = {k[0]: v for k, v in counts.items()}
    no_dividend = {c for m in _NO_DIVIDEND.finditer(prospectus) for c in _classes(m[1])}
    sharing = {c: v for c, v in counts.items() if v and c not in no_dividend}
    if not totals or not sharing or (len(sharing) > 1 and not set(sharing) <= _equal_rights(prospectus)):
        raise Unknown("its prospectus does not say that its classes of shares have equal rights to profit")
    return sum(sharing.values()) - _held_by_subsidiary(prospectus, sharing)


def _held_by_subsidiary(prospectus: str, sharing: dict) -> int:
    """Shares the company holds in itself through a subsidiary: outstanding in law, not in its accounts."""
    if not _HELD_BY_SUBSIDIARY.search(prospectus):
        return 0
    held = {(_whole(n), _classes(c)[0]) for n, c in _TO_SUBSIDIARY.findall(prospectus)}
    if len(held) != 1 or next(iter(held))[1] not in sharing:
        raise Unknown("its prospectus does not say plainly how many of its shares a subsidiary holds")
    return held.pop()[0]


def _closing(text: str) -> Optional[tuple]:
    """(day, shares sold, price, whether those shares include the underwriters' whole option)"""
    found = _CLOSED.search(text)
    if not found:
        return None
    # The option and the price follow the number sold, in the same sentence.
    told = text[found.start(): found.end() + 600]
    price = _AT_PRICE.search(told)
    return (datetime.strptime(found["day"], "%B %d, %Y").date(), _whole(found["sold"]),
            Decimal(price[1]) if price else None, bool(_INCLUDES_OPTION.search(told)))


def _check_sold(prospectus: str, sold: int, with_option: bool) -> None:
    """The number sold must be the number offered, plus the whole option only where the report says so."""
    def offered(number: int) -> bool:
        return bool(re.search(rf"(?<![\d,]){number:,} (?:common |ordinary |Class [A-Z] (?:common |ordinary )?)?shares", prospectus, re.IGNORECASE))

    options = {_whole(n) for n in _OPTION.findall(prospectus)}
    includes = any(offered(sold - option) for option in options if option < sold)
    if includes != with_option or not (includes or offered(sold)):
        raise Unknown("the shares sold in its IPO do not match what its prospectus offered")


def read(prospectus_html: str, closing_html: str, prospectus_name: str, closing_name: str, filed: date) -> Optional[Listing]:
    """The IPO as both filings state it; None when the report is not about its closing."""
    closed = _closing(text_of(closing_html))
    if closed is None:
        return None
    day, sold, price, with_option = closed
    prospectus = text_of(prospectus_html)
    if _DEPOSITARY.search(prospectus):
        raise Unknown("its IPO sold depositary shares")
    stated = _ipo_price(prospectus)
    if price is not None and price != stated:
        raise Unknown("the report on its IPO gives a different price from its prospectus")
    _check_sold(prospectus, sold, with_option)
    shares = Decimal(_shares_after(prospectus, with_option))
    how = "with" if with_option else "without"
    count = ShareCount(day, shares, filed, f"{prospectus_name}, shares after the IPO {how} the underwriters' option")
    return Listing(day, stated, count, f"IPO price, {prospectus_name} and {closing_name}")


def latest(sec: SecXbrlSource, ticker: str, balance_sheet: date) -> Optional[Listing]:
    """The IPO that closed after `balance_sheet`; None when there was none."""
    cik = sec._get_cik(ticker)
    if not cik:
        return None
    recent = sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {})
    rows = list(zip(*(recent.get(k, []) for k in ("form", "accessionNumber", "primaryDocument", "filingDate"))))
    offers = [r for r in rows if r[0] in PROSPECTUS_FORMS
              and 0 < (date.fromisoformat(r[3]) - balance_sheet).days <= PRICE_MAX_AGE_DAYS]
    if not offers:
        return None
    offer = min(offers, key=lambda r: r[3])
    start = date.fromisoformat(offer[3])
    for form, accession, name, filed in sorted((r for r in rows if r[0] in CLOSING_FORMS), key=lambda r: r[3]):
        if 0 <= (date.fromisoformat(filed) - start).days <= CLOSING_WITHIN_DAYS:
            found = read(_document(sec, cik, offer), _document(sec, cik, (form, accession, name, filed)),
                         f"SEC {offer[0]} {offer[1]}", f"SEC {form} {accession}", date.fromisoformat(filed))
            if found:
                return found
    return None


def _document(sec: SecXbrlSource, cik: str, row: tuple) -> str:
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{row[1].replace('-', '')}/{row[2]}"
    return sec._fetch_bytes(url).decode("utf-8", "replace")
