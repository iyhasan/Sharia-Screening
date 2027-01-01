"""Prohibited sales of a partly allowed company, as its own filing publishes them.

A "mixed" company review may cite them under prohibited_sales (docs/COMPANY-REVIEWS.md). Lines
that hold only prohibited sales prove the least there is. The most is known only when the entry
also says why the cited lines hold every prohibited sale.
"""
from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Optional
from urllib.parse import urlsplit

from sharia_screener.exceptions import ValidationError
from sharia_screener.models import FigureRange

_FIELDS = {"period_start", "period_end", "lines", "covers_all"}
_LINE_FIELDS = {"line", "amount", "holds", "quote", "url"}
ZERO = Decimal("0")


def _date(value) -> Optional[date]:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _quotes(amount: Decimal, quote: str) -> bool:
    """Whether the quote prints the amount in dollars, thousands, millions or billions: catches a wrong scale."""
    for scale in (1, 10**3, 10**6, 10**9):
        printed = f"{(amount / scale).normalize():,f}"
        if re.search(rf"(?<![\d.,]){re.escape(printed)}(?:\.0+)?(?![\d]|[.,]\d)", quote):
            return True
    return False


def check(key: str, cited) -> dict:
    """The entry's prohibited_sales with amounts as text; ValidationError on anything unclear."""
    def fail(why):
        raise ValidationError(f"Company review {key}: prohibited_sales {why}")

    if not isinstance(cited, dict) or set(cited) - _FIELDS:
        fail(f"must be a mapping with only {', '.join(sorted(_FIELDS))}")
    start, end = _date(cited.get("period_start")), _date(cited.get("period_end"))
    if start is None or end is None or start >= end:
        fail("needs period_start and period_end, as YYYY-MM-DD")
    if "covers_all" in cited and not _text(cited["covers_all"]):
        fail("covers_all must say why no prohibited sales lie outside the cited lines")
    if not isinstance(cited.get("lines"), (list, tuple)) or not cited["lines"]:
        fail("needs a list of lines")
    lines = []
    for line in cited["lines"]:
        if not isinstance(line, dict) or set(line) != _LINE_FIELDS:
            fail(f"lines each need exactly {', '.join(sorted(_LINE_FIELDS))}")
        if not all(_text(line[f]) for f in ("line", "quote", "url")) or line["holds"] not in ("only", "some"):
            fail("lines need text, and holds must be only or some")
        address = urlsplit(line["url"])
        if address.scheme != "https" or not (address.hostname or "").endswith(".gov"):
            fail(f"line {line['line']!r} needs an https address of a government site, such as sec.gov")
        amount = line["amount"]
        if isinstance(amount, bool) or not isinstance(amount, (int, str, Decimal)) or not re.fullmatch(
                r"\d+(\.\d+)?", str(amount)):
            fail(f"line {line['line']!r} needs an amount in US dollars, as whole digits or text, not a float")
        if not _quotes(Decimal(str(amount)), line["quote"]):
            fail(f"line {line['line']!r}: the quote does not show the amount {amount}")
        lines.append({**line, "amount": str(amount)})
    if len({line["line"] for line in lines}) != len(lines):
        fail("names a line twice")
    return {**cited, "lines": lines}


def _problem(cited: dict, financials, least: Decimal) -> str:
    """Why the cited figures do not belong to these financials, or ""."""
    period = (financials.income_period_start, financials.income_period_end)
    if period != (_date(cited["period_start"]), _date(cited["period_end"])):
        return (f"the company review's prohibited sales are for {cited['period_start']} to {cited['period_end']}, "
                f"not the screened income period {period[0] or 'unknown'} to {period[1] or 'unknown'}")
    if financials.statement_currency:
        return "the company review's prohibited sales are in US dollars, the statements are not"
    if financials.total_income is not None and least > financials.total_income:
        return "the company review's prohibited sales exceed total income"
    return ""


def apply(financials, cited: dict):
    """The financials with the cited sales inside non-permissible income: exact, a range, or a floor.

    What the provider found stays in. Its own prohibited revenue may be the same sales, so the
    low end never counts both, and the high end always does.
    """
    amounts = [(Decimal(line["amount"]), line["holds"]) for line in cited["lines"]]
    least = sum((a for a, holds in amounts if holds == "only"), ZERO)
    most = sum((a for a, _ in amounts), ZERO) if "covers_all" in cited else None
    problem = _problem(cited, financials, least)
    if problem:
        # The caller tied the clearance to figures, so without them it is not a clearance.
        least, most = ZERO, None

    known, found = financials.non_permissible_income, financials.ranges.get("non_permissible_income")
    if known is not None:
        low, high = known, known
    elif found is not None:
        low, high = found.low, found.high
    else:
        low, high = financials.non_permissible_income_floor or ZERO, None
    revenue = financials.prohibited_revenue_found
    low = max(low, least) if revenue is None else low - revenue + max(revenue, least)
    high = None if high is None or most is None else high + most

    why = problem or "; ".join(
        f"{line['line']} {line['amount']} ({'only' if line['holds'] == 'only' else 'also holds'} "
        f"{'prohibited' if line['holds'] == 'only' else 'allowed'} sales, {line['url']})" for line in cited["lines"])
    if not problem:
        why = f"prohibited sales cited by the company review: {why}; " + (
            f"these hold all of them: {cited['covers_all']}" if most is not None else "others may exist, so no upper bound")
    notes = [*financials.estimation_notes, why]
    if low == high:
        return replace(financials, non_permissible_income=low, estimation_notes=notes)
    reason = (financials.unknown_reasons or {}).get("non_permissible_income")
    reasons = {**(financials.unknown_reasons or {}),
               "non_permissible_income": "; ".join(r for r in ("" if known is not None else reason, why) if r)}
    whole = FigureRange(low, high, "; ".join(w for w in (
        found.why if found else f"other non-permissible income {known}" if known is not None else "", why) if w))
    return replace(
        financials, non_permissible_income=None, non_permissible_income_floor=low or None,
        non_permissible_income_coverage="unknown", unknown_reasons=reasons, estimation_notes=notes,
        ranges={**financials.ranges, "non_permissible_income": whole},
        # The provider's estimate knows nothing of these sales. With no upper bound for them it bounds nothing.
        estimates={} if most is None else {
            name: FigureRange(low, max(low, e.high + most), f"{e.why}; {why}") for name, e in financials.estimates.items()})
