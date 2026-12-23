"""Market cap at a past date, or averaged over a window (rulings: market_cap_date).

Price: Yahoo's daily close, restated by Yahoo for every later split but not for
dividends, so every close is on today's share basis. Shares: an SEC count is on the
basis of its own date, so it is multiplied by every split whose ex-date falls after
that date. Price times the moved count is then the actual price times the actual count,
whichever side of a split each was taken on: a pre-split price never meets a
post-split count.
"""
from __future__ import annotations

import calendar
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


def _average(points: list, counts: list, splits: list, window: dict) -> dict:
    caps, used = [], {}
    for day, close in points:
        count = count_on_or_before(counts, day)
        caps.append(_cap(close, count, splits))
        used[count.day] = count
    return {
        "value": _whole_dollars(sum(caps, Decimal("0")) / len(caps)),
        "window": {**window, "points": len(caps), "first": points[0][0], "last": points[-1][0]},
        "price": {"source": PRICE_SOURCE},
        "shares": [_count_detail(c, splits) for _, c in sorted(used.items())],
        "splits": [{"ex_date": s.day, "ratio": s.ratio} for s in splits
                   if s.day > min(used) and s.day <= points[-1][0]],
    }


def month_start(day: date, months_back: int) -> date:
    index = day.year * 12 + day.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def month_end_average(today: date, months: int, closes: dict, counts: list, splits: list) -> dict:
    """Average of the last close of each of the `months` whole months before today's month.

    MSCI §2.2: months before the price history starts are left out; a month with no
    close after it has started is a gap, and the average is unknown.
    """
    points = []
    for back in range(months, 0, -1):
        start = month_start(today, back)
        end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        in_month = [d for d in closes if start <= d <= end]
        if in_month:
            last = max(in_month)
            points.append((last, closes[last]))
        elif points:
            raise Unknown(f"no Yahoo close in {start:%Y-%m}")
    if not points:
        raise Unknown(f"no Yahoo close in the {months} months before {today:%Y-%m}")
    window = {"frequency": "month-end", "months": months,
              "start": month_start(today, months), "end": month_start(today, 0) - timedelta(days=1)}
    return _average(points, counts, splits, window)


def daily_average(today: date, start: date, closes: dict, counts: list, splits: list) -> dict:
    """Average over every close from `start` to the day before `today`; the history must reach back to `start`."""
    days = sorted(d for d in closes if start <= d < today)
    if not days or (days[0] - start).days > PRICE_LOOKBACK_DAYS:
        raise Unknown(f"the Yahoo price history does not reach back to {start}")
    window = {"frequency": "daily", "start": start, "end": today - timedelta(days=1)}
    return _average([(d, closes[d]) for d in days], counts, splits, window)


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


def screened_class_equivalent(classes: list, weights: dict, screened: str) -> Decimal:
    """All classes' shares in units of the screened class, by economic weight (owner ruling 2026-12-17)."""
    return sum((shares * weights[m] for m, shares in classes), Decimal("0")) / weights[screened]


def describe(basis: dict) -> str:
    """One report sentence: which market cap the market-cap method divided by, and from what."""
    method = basis["method"]
    if basis.get("value") is None:
        return f"Market cap ({method}): unknown, {basis.get('unknown_reason')}."
    if method == "provider_current":
        return f"Market cap ({method}): {basis['value']}, the data provider's figure on the screening day."
    if "source" in basis:
        return f"Market cap ({method}): {basis['value']} on {basis['date']}, as given by the {basis['source']}."
    if "window" in basis:
        w, shares = basis["window"], basis["shares"]
        text = (f"Market cap ({method}): {basis['value']}, the average of {w['points']} {w['frequency']} values "
                f"from {w['first']} to {w['last']}, with {len(shares)} SEC share counts dated "
                f"{shares[0]['as_of']} to {shares[-1]['as_of']}")
        if basis["splits"]:
            text += "; splits " + ", ".join(f"{s['ratio']}-for-1 on {s['ex_date']}" for s in basis["splits"])
        return text + "."
    price, shares = basis["price"], basis["shares"]
    return (f"Market cap ({method}): {basis['value']} on {basis['date']} = close {price['close']} on {price['date']} "
            f"x {shares['shares']} shares as of {shares['as_of']} ({shares['source']}) "
            f"x split factor {shares['split_factor_to_today']}.")
