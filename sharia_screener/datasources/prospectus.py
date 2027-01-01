"""Figures of a newly listed company from its IPO prospectus, until its first report.

SEC's structured data has no figures of a company that has filed no 10-K, 10-Q, 20-F or
40-F yet: the statements are printed tables in its 424B prospectus. They are read under
the rules of an IFRS filer's lines: every line is sorted by its label
(data/printed_labels.json), the lines must add up to the printed totals, and a line that
cannot be sorted leaves a range. docs/ESTIMATES.md section 8.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Optional

from sharia_screener.datasources import ifrs_statements as lines_of
from sharia_screener.datasources import printed_tables as printed
from sharia_screener.datasources.sec_xbrl_source import ANNUAL_FORMS, QUARTERLY_FORMS, SecXbrlSource
from sharia_screener.datasources.statement_lines import BalanceSheet, StatementLine, adds_up

_FILE = Path(__file__).parent.parent / "data" / "printed_labels.json"
_ZERO = Decimal("0")
FORMS = ("424B4", "424B1", "424B3")
MAX_READS = 3
_TITLE = re.compile(r"(?:balance sheets?|statements? of (?:financial (?:position|condition)|operations|income|loss|"
                    r"profit|comprehensive|net)|income statements?)", re.IGNORECASE)
_SCALE = re.compile(r"\b(thousands|millions|billions|000['’]?s)\b", re.IGNORECASE)
_SCALES = {"thousands": 3, "millions": 6, "billions": 9}
# Read in the title, headings and totals; more than one, or none, leaves the currency unknown.
_CURRENCIES = {
    "USD": r"US\$|U\.S\. dollar|US dollar|\bUSD\b", "KRW": r"\bwon\b|₩|\bKRW\b", "CNY": r"\bRMB\b|renminbi|\bCNY\b",
    "EUR": r"\beuros?\b|€|\bEUR\b", "GBP": r"£|\bGBP\b|pounds? sterling", "CHF": r"\bCHF\b|swiss franc",
    "CAD": r"canadian dollar|\bCAD\b|C\$", "JPY": r"\byen\b|¥|\bJPY\b", "HKD": r"HK\$|hong kong dollar",
    "SGD": r"S\$|singapore dollar", "AUD": r"A\$|australian dollar", "INR": r"rupee|₹|\bINR\b",
    "ILS": r"\bNIS\b|shekel|₪", "BRL": r"R\$|\breais\b", "MYR": r"ringgit|\bRM\b", "TWD": r"NT\$",
}
_TOTAL_ASSETS = re.compile(r"^total assets$", re.IGNORECASE)
_TOTAL_LIABILITIES = re.compile(r"^total liabilities$", re.IGNORECASE)
_BOTH_SIDES = re.compile(r"^total (liabilities\b.*(equity|deficit|deficiency)|.*(equity|deficit).* and liabilities)", re.IGNORECASE)
_REVENUE = re.compile(r"^(total )?(net )?(operating )?(revenues?|sales)(, net|, total)?$|^total net (revenues?|sales)$", re.IGNORECASE)
_INTEREST = re.compile(r"^interest income( earned)?(, (current|third part(y|ies)))?$", re.IGNORECASE)
_WITH_INTEREST = re.compile(r"^(?!.*(attributable|non-?controlling|minority)).*(interest.*income|income.*interest|financ\w+ income|"
                            r"investment income|dividend)", re.IGNORECASE)
_OPERATING_RESULT = re.compile(r"^((total )?operating (income|loss|profit)|(income|loss|profit).* from operations)", re.IGNORECASE)
_RESULT = re.compile(r"^net (income|loss|profit|\(loss)|^(profit|loss|income).* for the (year|period)", re.IGNORECASE)
_NOT_REPORTED = re.compile(r"pro[- ]?forma|as adjusted|%|change", re.IGNORECASE)
_NOTES = re.compile(r"\s*\((?:(?:notes?|including|net of)\b[^)]*|\d{1,2}|[a-z])\)", re.IGNORECASE)
_NO_LINE = re.compile(r"^(sub)?total\b", re.IGNORECASE)


@lru_cache(maxsize=1)
def _labels() -> dict:
    table = json.loads(_FILE.read_text(encoding="utf-8"))
    return {side: [(re.compile(p), role) for p, role in table[side]] for side in ("assets", "liabilities")}


def _role(label: str, side: str) -> Optional[str]:
    return next((role for pattern, role in _labels()[side] if pattern.search(label.lower())), None)


@dataclass(frozen=True)
class Statement:
    at: int  # the table's place in the document
    end: date
    unit: Optional[str]
    scale: Decimal
    rows: tuple  # (label, value) in the column of `end`, unscaled
    months: Optional[int] = None


def _heading_rows(table) -> tuple:
    """The rows above the first figures; years over the columns are no figures."""
    for i, row in enumerate(table.rows):
        values = [printed.number(c.text) for c in row]
        if row and printed.number(row[0].text) is None and any(
                v is not None and ("," in c.text or not 1990 < v < 2100) for c, v in zip(row, values)):
            return table.rows[:i]
    return table.rows


def _title(table) -> str:
    """The table's own title: the text from the last statement name before it."""
    names = list(_TITLE.finditer(table.before))
    return table.before[names[-1].start():] if names else ""


def _unit_of(heading: str, text: str, columns_text: str) -> Optional[str]:
    """The currency over the column itself, else the only one the title and headings name."""
    def named(words):
        return {code for code, pattern in _CURRENCIES.items() if re.search(pattern, words, re.IGNORECASE)}
    found = named(heading) or named(text)
    if not found and "$" in columns_text:
        return "USD"
    return found.pop() if len(found) == 1 else None


def _columns(table, total_row) -> list:
    """(column, end date, heading) of each period reported once: no pro forma and no translation for convenience."""
    heading = _heading_rows(table)
    columns = printed.value_columns(total_row)
    texts = printed.headings(heading, columns)
    dates = printed.column_dates(heading, columns, _title(table))
    kept = [(i, d, t) for i, (d, t) in enumerate(zip(dates, texts)) if d and not _NOT_REPORTED.search(t)]
    own = [k for k in kept if "US$" not in k[2]] if any("US$" not in k[2] for k in kept) else kept
    once = [k for k in own if sum(o[1] == k[1] for o in own) == 1]
    return [(columns, *k) for k in once]


def _rows(table_rows, columns: list, i: int) -> tuple:
    read = (printed.read_row(row, columns) for row in table_rows)
    return tuple((_NOTES.sub("", r.label).strip(" :"), r.values[i]) for r in read)


def _statement(at: int, table, total_row, wanted_months=None) -> list:
    heading = _heading_rows(table)
    title = _title(table)
    words = " ".join([title, *(c.text for row in heading for c in row)])
    scale = _SCALE.search(words)
    power = _SCALES.get(scale.group(1).lower(), 3) if scale else 0
    found = []
    for columns, i, end, text in _columns(table, total_row):
        unit = _unit_of(text, words, " ".join(c.text for row in table.rows for c in row[:4]))
        found.append(Statement(at, end, unit, Decimal(10) ** power, _rows(table.rows, columns, i), _months(text)))
    return found


def _months(heading: str) -> Optional[int]:
    text = heading.lower()
    if re.search(r"\b(fiscal )?years? ended|twelve months|12 months", text):
        return 12
    word = re.search(r"\b(three|six|nine|\d{1,2})[- ]months?\b", text)
    return {"three": 3, "six": 6, "nine": 9}.get(word.group(1)) or int(word.group(1)) if word else None


def _row_like(table, pattern):
    return next((row for row in table.rows if row and pattern.search(_NOTES.sub("", row[0].text).strip(" :"))
                 and printed.value_columns(row)), None)


def _value(rows, pattern) -> Optional[Decimal]:
    found = {v for label, v in rows if v is not None and pattern.search(label)}
    return found.pop() if len(found) == 1 else None


def _balance_sheets(tables: list) -> list:
    """The company's own balance sheets: the first one, and those that repeat one of its totals.

    A prospectus may also hold the statements of a business the company bought (Vimeo's in
    Bending Spoons'); those share no total assets with the company's.
    """
    found = []
    for at, table in enumerate(tables):
        total = _row_like(table, _TOTAL_ASSETS)
        if not total or not _TITLE.search(_title(table) + " ".join(c.text for r in table.rows[:3] for c in r)):
            continue
        sheets = _statement(at, table, total)
        if _row_like(table, _BOTH_SIDES) is None:
            sheets = [_with_next(tables, s, len(printed.value_columns(total))) for s in sheets]
        found += [s for s in sheets if s]
    own, known = [], set()
    for group in _by_table(found):
        totals = {(s.end, _value(s.rows, _TOTAL_ASSETS) * s.scale) for s in group if _value(s.rows, _TOTAL_ASSETS)}
        full = [s for s in group if _value(s.rows, _BOTH_SIDES) is not None]
        if full and (not known or _shares(totals, known)):
            own += full
            known |= totals
    return own


def _shares(totals: set, known: set) -> bool:
    # A summary may be rounded to a coarser unit than the statement itself.
    return any(day == other and abs(a - b) <= max(a, b) / 1000 for day, a in totals for other, b in known)


def _by_table(statements: list) -> list:
    groups = {}
    for s in statements:
        groups.setdefault(s.at, []).append(s)
    return list(groups.values())


def _with_next(tables: list, sheet: Statement, columns: int) -> Optional[Statement]:
    """A balance sheet continued in the next table, on the next page."""
    for table in tables[sheet.at + 1: sheet.at + 3]:
        total = _row_like(table, _BOTH_SIDES)
        if total and len(printed.value_columns(total)) == columns:
            own = tables[sheet.at]
            i = next(k for cols, k, end, _ in _columns(own, _row_like(own, _TOTAL_ASSETS)) if end == sheet.end)
            return Statement(sheet.at, sheet.end, sheet.unit, sheet.scale,
                             sheet.rows + _rows(table.rows, printed.value_columns(total), i))
    return None


def _lines(rows) -> tuple:
    return tuple((label, value) for label, value in rows
                 if label and value is not None and not _NO_LINE.search(label) and not _year_row(label))


def _year_row(label: str) -> bool:
    return label.lower() in ("notes", "note") or bool(re.match(r"^\(?((expressed |amounts )?in (thousand|million|billion|us\b|u\.s))", label.lower()))


def read_sheet(sheet: Statement) -> tuple:
    """(BalanceSheet, roles) of the printed lines; its problem says why they can't be trusted."""
    labels = [label for label, _ in sheet.rows]
    top = next(i for i, label in enumerate(labels) if _TOTAL_ASSETS.search(label))
    bottom = next((i for i, label in enumerate(labels) if i > top and _TOTAL_LIABILITIES.search(label)), None)
    total, both = sheet.rows[top][1], _value(sheet.rows[top:], _BOTH_SIDES)
    if bottom is None or total is None or both != total:
        return BalanceSheet((), (), problem="the prospectus's balance sheet prints no total liabilities, or its two "
                                            "sides differ"), {}
    assets, owed = _lines(sheet.rows[:top]), _lines(sheet.rows[top + 1: bottom])
    one = Decimal("1")
    if not adds_up([v for _, v in assets], total, one) or not adds_up([v for _, v in owed], sheet.rows[bottom][1] or _ZERO, one):
        return BalanceSheet((), (), problem="the printed balance-sheet lines do not add up to their totals"), {}
    named = {side: tuple(StatementLine(f"{prefix}{label}", value * sheet.scale) for label, value in lines)
             for side, prefix, lines in (("assets", "", assets), ("liabilities", "", owed))}
    roles = {line.concept: _role(line.concept, "liabilities") for line in named["liabilities"]}
    roles.update({line.concept: _role(line.concept, "assets") for line in named["assets"]})
    clash = {ln.concept for ln in named["assets"]} & {ln.concept for ln in named["liabilities"]}
    roles.update(dict.fromkeys(clash))  # one label on both sides (deferred tax): sorted as neither
    return BalanceSheet(named["assets"], named["liabilities"], sheet.scale), roles


def _income(tables: list, before: int) -> Optional[tuple]:
    """(revenue statement, statement with an interest line or None) for the company's latest full year.

    `before` is the first table of another business's balance sheet. The company's own
    statements come first; another table counts only when it repeats the same revenue.
    """
    found = []
    for at, table in enumerate(tables[:before]):
        revenue = _row_like(table, _REVENUE)
        if revenue and _row_like(table, _RESULT):
            found += [s for s in _statement(at, table, revenue) if (s.months or _title_months(table)) == 12]
    found = [s for s in found if _value(s.rows, _REVENUE)]
    if not found:
        return None
    end = max(s.end for s in found)
    first = next(s for s in found if s.end == end)
    amount = _value(first.rows, _REVENUE) * first.scale
    same = [s for s in found if s.end == end and _shares({(end, _value(s.rows, _REVENUE) * s.scale)}, {(end, amount)})]
    return first, next((s for s in same if any(_WITH_INTEREST.search(label) for label, _ in s.rows)), None)


def _title_months(table) -> Optional[int]:
    return _months(_title(table))


def _interest(statement: Optional[Statement], start: str, end: str) -> dict:
    detail = {"status": "not_reported", "value": None, "tag": None, "operating": None,
              "period": f"FY {start} to {end}", "upper_bound": None, "notes": []}
    if statement is None:
        return detail
    named = [(i, label, v) for i, (label, v) in enumerate(statement.rows) if v is not None and _WITH_INTEREST.search(label)]
    exact = [n for n in named if _INTEREST.search(n[1])]
    if len(named) != 1 or not exact or exact[0][2] < 0:
        detail["notes"].append("the prospectus gives no line of interest income alone: "
                               + "; ".join(f"{label} {v * statement.scale}" for _, label, v in named))
        return detail
    at, label, value = exact[0]
    above = any(_OPERATING_RESULT.search(name) for name, _ in statement.rows[:at])
    detail.update(value=value * statement.scale, tag=f"'{label}' in the prospectus",
                  status="reported" if value else "reported_zero", operating=not above)
    return detail


def figures(html: str, source: str) -> dict:
    """SecXbrlSource.get_financials's figures from a prospectus; {} when it prints no usable balance sheet."""
    tables = printed.tables(html)
    sheets = _balance_sheets(tables)
    if not sheets:
        return {}
    read = sorted(((s, *read_sheet(s)) for s in sheets), key=lambda r: (r[0].end, r[1].problem is None), reverse=True)
    sheet, lines, roles = read[0]
    own = {s.at for s in sheets}
    others = [at for at, t in enumerate(tables) if at > max(own) and _row_like(t, _TOTAL_ASSETS) and _row_like(t, _BOTH_SIDES)]
    income = _income(tables, min(others, default=len(tables)))
    unit, day = sheet.unit, sheet.end.isoformat()
    revenue = start = end = None
    if income and income[0].unit == unit:
        end = income[0].end.isoformat()
        start = printed.year_before(income[0].end).isoformat()
        revenue = _value(income[0].rows, _REVENUE) * income[0].scale
    parts = [lines_of.debt_of(lines, roles, {}), lines_of.deposits_of(lines, roles), lines_of.tangible_of(lines, roles)]
    ranges = {name: r for part in parts for name, r in part.pop("ranges", {}).items()}
    found = {name: value for part in parts for name, value in part.items()}
    where = f"figures read from the printed tables of {source}, as the company has filed no annual or quarterly report yet"
    return {
        "statement_currency": unit,
        "total_income": revenue,
        "total_assets": _value(sheet.rows, _TOTAL_ASSETS) * sheet.scale,
        "shares_outstanding": None,
        "interest_income_detail": _interest(income[1], start, end) if start else None,
        "income_problem": None if revenue else "the prospectus prints no full-year revenue line that can be read",
        "as_of": f"balance sheet {day}" + (f"; income FY {start} to {end}" if start else ""),
        "balance_sheet_date": day,
        "income_period_start": start,
        "income_period_end": end,
        **dict.fromkeys(("tangible_assets", "interest_bearing_debt", "finance_leases", "cash_equivalents",
                         "interest_bearing_securities", "debt_problem", "securities_problem")),
        **found,
        "debt_notes": [where, *found["debt_notes"]],
        "ranges": ranges,
    }


def latest(sec: SecXbrlSource, ticker: str) -> dict:
    """The figures from the newest prospectus of a company that has filed no periodic report; else {}."""
    cik = sec._get_cik(ticker)
    if not cik:
        return {}
    recent = sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {})
    rows = list(zip(*(recent.get(k, []) for k in ("form", "accessionNumber", "primaryDocument", "filingDate"))))
    if any(form in ANNUAL_FORMS | QUARTERLY_FORMS for form, *_ in rows):
        return {}
    # A supplement often repeats no statements, so the newest one that prints them is used.
    for form, accession, name, day in [r for r in rows if r[0] in FORMS][:MAX_READS]:
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{name}"
        found = figures(sec._fetch_bytes(url).decode("utf-8", "replace"), f"SEC {form} {accession} of {day}")
        if found:
            return found
    return {}
