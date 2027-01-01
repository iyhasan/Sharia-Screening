"""Financial statements printed as HTML tables, for filings without XBRL (IPO prospectuses).

A figure is taken by its row label and by the column its date heads. Nothing is read from
position alone: prospectus.py keeps a statement only when its lines add up to its totals.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from html.parser import HTMLParser
from typing import Optional

_NUMBER = re.compile(r"^\(?-?[$€£]?\s*\(?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\)?$")
_NIL = {"—", "–", "-", "— —"}
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december")
_DAY = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s*(\d{1,2})\b", re.IGNORECASE)
_DAY_FIRST = re.compile(r"\b(\d{1,2})\s+(" + "|".join(_MONTHS) + r")\b", re.IGNORECASE)
_YEAR = re.compile(r"\b(20\d\d)\b")
_BEFORE = 600  # characters of text kept from before a table: its title and unit


@dataclass(frozen=True)
class Cell:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Table:
    before: str
    rows: tuple  # of tuples of Cell


@dataclass(frozen=True)
class Row:
    label: str
    values: tuple  # Decimal or None, one per value column


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._open, self._text = [], [], ""

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._open.append([])
            self.tables.append((self._text[-_BEFORE:], self._open[-1]))
            self._text = ""
        elif tag == "tr" and self._open:
            self._open[-1].append([])
        elif tag in ("td", "th") and self._open and self._open[-1]:
            row = self._open[-1][-1]
            span = dict(attrs).get("colspan") or "1"
            start = row[-1][1] if row else 0
            row.append([start, start + (int(span) if span.isdigit() else 1), ""])
        elif tag in ("br", "p", "div"):
            self.handle_data(" ")

    def handle_endtag(self, tag):
        if tag == "table" and self._open:
            self._open.pop()

    def handle_data(self, data):
        if self._open and self._open[-1] and self._open[-1][-1]:
            self._open[-1][-1][-1][2] += data
        elif not self._open:
            self._text = (self._text + data)[-4 * _BEFORE:]


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u200b", "")).strip()


def tables(html: str) -> list:
    reader = _Reader()
    reader.feed(html)
    return [Table(_clean(before), tuple(tuple(Cell(a, b, t) for a, b, raw in row if (t := _clean(raw))) for row in rows))
            for before, rows in reader.tables]


def number(text: str) -> Optional[Decimal]:
    if text in _NIL:
        return Decimal("0")
    if not _NUMBER.match(text):
        return None
    value = Decimal(re.sub(r"[^\d.]", "", text))
    return -value if "(" in text or "-" in text else value


def _label(row: tuple) -> str:
    return row[0].text if row and number(row[0].text) is None and row[0].text not in ("$", ")") else ""


def value_columns(row: tuple) -> list:
    """The row's figures; a total is filled in for every period, so its row shows the columns."""
    return [cell for cell in row if number(cell.text) is not None]


def read_row(row: tuple, columns: list) -> Row:
    """The row's figures by column. A column of note numbers lies between no figures, so it is left out."""
    found = []
    for column in columns:
        near = [n for c in row if abs(c.end - column.end) <= 1 and (n := number(c.text)) is not None]
        found.append(near[0] if len(near) == 1 else None)
    return Row(_label(row), tuple(found))


def _day_in(text: str) -> Optional[tuple]:
    days = {(_MONTHS.index(m.lower()) + 1, int(d)) for m, d in _DAY.findall(text)}
    days |= {(_MONTHS.index(m.lower()) + 1, int(d)) for d, m in _DAY_FIRST.findall(text)}
    return days.pop() if len(days) == 1 else None


def headings(rows, columns: list) -> list:
    """The text above each column: every heading cell that reaches over it, top to bottom."""
    return [" ".join(c.text for row in rows for c in row if c.start < column.end and c.end > column.start)
            for column in columns]


def column_dates(rows, columns: list, title: str = "") -> list:
    """The one date in each column's heading, or None. The title gives what every heading leaves out:
    "As at March 31, 2026 and 2025" over columns headed 2026 and 2025."""
    found, title_years = [], set(_YEAR.findall(title))
    for text in headings(rows, columns):
        day, years = _day_in(text), set(_YEAR.findall(text))
        if not day and not _DAY.search(text) and not _DAY_FIRST.search(text):
            day = _day_in(title)
        if not years and len(columns) == 1:
            years = title_years
        try:
            found.append(date(int(years.pop()), *day) if day and len(years) == 1 else None)
        except ValueError:
            found.append(None)
    return found


def year_before(end: date) -> date:
    """The first day of the twelve months that end on `end`."""
    after = end + timedelta(days=1)
    return after.replace(year=after.year - 1) if (after.month, after.day) != (2, 29) else date(after.year - 1, 3, 1)
