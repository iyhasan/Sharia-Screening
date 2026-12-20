"""Market cap at a past date, or averaged over a window (rulings: market_cap_date).

Price: Yahoo's daily close, restated by Yahoo for every later split but not for
dividends, so every close is on today's share basis. Shares: an SEC count is on the
basis of its own date, so it is multiplied by every split whose ex-date falls after
that date. Price times the moved count is then the actual price times the actual count,
whichever side of a split each was taken on: a pre-split price never meets a
post-split count.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

# "Near" a date: the last close on or before it, at most this many days earlier
# (a weekend plus a holiday, or a longer market closure).
PRICE_LOOKBACK_DAYS = 7
# The latest share count on or before a date, at most this old: filers report one each quarter.
SHARE_COUNT_MAX_AGE_DAYS = 120
PRICE_SOURCE = "Yahoo Finance daily close (split-adjusted to today's shares, not dividend-adjusted)"


@dataclass(frozen=True)
class Split:
    day: date  # ex-date
    ratio: Decimal  # new shares per old share


@dataclass(frozen=True)
class ShareCount:
    day: date
    shares: Decimal
    filed: date
    source: str


class Unknown(Exception):
    """The market cap cannot be computed; the message says why."""


def split_factor_after(splits: list, day: date) -> Decimal:
    factor = Decimal("1")
    for split in splits:
        if split.day > day:
            factor *= split.ratio
    return factor


def unambiguous_counts(counts: list, splits: list) -> list:
    """Counts whose split basis is known: none with a split between its date and its filing.

    A filing may restate a count for a split made before it was filed (SAB Topic 4C),
    so such a count could be on either basis.
    """
    return [c for c in counts if not any(c.day < s.day <= c.filed for s in splits)]


def close_on_or_before(closes: dict, day: date) -> tuple:
    for back in range(PRICE_LOOKBACK_DAYS + 1):
        on = day - timedelta(days=back)
        if on in closes:
            return on, closes[on]
    raise Unknown(f"no Yahoo close on {day} or in the {PRICE_LOOKBACK_DAYS} days before")


def count_on_or_before(counts: list, day: date) -> ShareCount:
    known = [c for c in counts if c.day <= day]
    if not known:
        raise Unknown(f"no SEC share count dated on or before {day}")
    latest = max(known, key=lambda c: c.day)
    if (day - latest.day).days > SHARE_COUNT_MAX_AGE_DAYS:
        raise Unknown(f"the latest SEC share count before {day} is dated {latest.day}, "
                      f"over {SHARE_COUNT_MAX_AGE_DAYS} days earlier")
    return latest


def _cap(close: Decimal, count: ShareCount, splits: list) -> Decimal:
    return close * count.shares * split_factor_after(splits, count.day)


def _whole_dollars(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _count_detail(count: ShareCount, splits: list) -> dict:
    return {"as_of": count.day, "shares": count.shares, "source": count.source,
            "split_factor_to_today": split_factor_after(splits, count.day)}


def on_date(day: date, closes: dict, counts: list, splits: list) -> dict:
    price_day, close = close_on_or_before(closes, day)
    count = count_on_or_before(counts, day)
    return {
        "value": _whole_dollars(_cap(close, count, splits)),
        "date": day,
        "price": {"date": price_day, "close": close, "source": PRICE_SOURCE},
        "shares": _count_detail(count, splits),
    }


def sec_share_counts(company_facts: dict) -> list:
    """Every SEC shares-outstanding count in companyfacts, each from the filing that first reported it.

    Later filings restate earlier counts for splits, so only the first report of a
    date keeps that date's basis. On one date a balance-sheet count wins over a cover-page one.
    """
    tags = (("dei", "EntityCommonStockSharesOutstanding", "cover page"),
            ("us-gaap", "CommonStockSharesOutstanding", "balance sheet"))
    first = {}
    for rank, (taxonomy, tag, where) in enumerate(tags):
        entries = company_facts.get("facts", {}).get(taxonomy, {}).get(tag, {}).get("units", {}).get("shares", [])
        for e in entries:
            if e.get("start") or e.get("val") is None or not e.get("filed"):
                continue
            key = (e["end"], rank)
            if key not in first or e["filed"] < first[key]["filed"]:
                first[key] = {**e, "where": where}
    by_day = {}
    for (end, _), e in sorted(first.items()):
        by_day[end] = ShareCount(date.fromisoformat(end), Decimal(str(e["val"])), date.fromisoformat(e["filed"]),
                                 f"SEC {e.get('form')} {e.get('accn')} {e['where']}")
    return [by_day[d] for d in sorted(by_day)]
