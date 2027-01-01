"""Market cap at a past date, or averaged over a window (rulings: market_cap_date).

A pre-split price must never meet a post-split count. A price source is one of two kinds:

- As traded (the SEC's data): the close and the count are each on their own date's basis,
  and nothing says when a split was. `check_same_basis` refuses a pair a split may part.
- A history restated for every later split, not for dividends (a licensed vendor's): every
  close is on today's basis, so a count is multiplied by every split after its own date.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

# "Near" a date: the last close on or before it, at most this many days earlier
# (a weekend plus a holiday, or a longer market closure).
PRICE_LOOKBACK_DAYS = 7
# As-traded prices exist only for some days, so the newest before a date is used, at most this old.
PRICE_MAX_AGE_DAYS = 120
# The latest share count on or before a date, at most this old: filers report one each quarter.
SHARE_COUNT_MAX_AGE_DAYS = 120
# Between two closes in a row, a move this large may be a split (5-for-4 and more, or reverse).
SPLIT_LIKE_MOVE = (Decimal("0.81"), Decimal("1.24"))
# A count this close to the one before it was not restated for a split.
STEADY_COUNT = Decimal("0.15")
_PREVIOUS_COUNT_DAYS = 200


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


def close_on_or_before(closes: dict, day: date, lookback: int = PRICE_LOOKBACK_DAYS) -> tuple:
    for back in range(lookback + 1):
        on = day - timedelta(days=back)
        if on in closes:
            return on, closes[on]
    raise Unknown(f"no close on {day} or in the {lookback} days before")


def count_on_or_before(counts: list, day: date) -> ShareCount:
    known = [c for c in counts if c.day <= day]
    if not known:
        raise Unknown(f"no SEC share count dated on or before {day}")
    latest = max(known, key=lambda c: c.day)
    if (day - latest.day).days > SHARE_COUNT_MAX_AGE_DAYS:
        raise Unknown(f"the latest SEC share count before {day} is dated {latest.day}, "
                      f"over {SHARE_COUNT_MAX_AGE_DAYS} days earlier")
    return latest


def split_like_moves(closes: dict) -> list:
    """The pairs of consecutive days between which the price moved as a split would move it."""
    days, (down, up) = sorted(closes), SPLIT_LIKE_MOVE
    return [(a, b) for a, b in zip(days, days[1:]) if not down < closes[b] / closes[a] < up]


def _count_held_steady(count: ShareCount, counts: list, price_day: date, moves: list) -> bool:
    """Whether a count from the price's side of every move is close to this one: a split would have changed it."""
    if price_day > count.day:
        after = max(moves[-1][1], price_day)
        beyond = [c for c in counts if c.day >= after and (c.day - count.day).days <= _PREVIOUS_COUNT_DAYS]
        other = min(beyond, key=lambda c: c.day, default=None)
    else:
        until = min(moves[0][0], price_day)
        beyond = [c for c in counts if c.day <= until and (count.day - c.day).days <= _PREVIOUS_COUNT_DAYS]
        other = max(beyond, key=lambda c: c.day, default=None)
    return other is not None and abs(count.shares / other.shares - 1) <= STEADY_COUNT


def check_same_basis(count: ShareCount, counts: list, price_day: date, closes: dict) -> None:
    """Unknown unless the as-traded price and the count are on one split basis.

    `closes` are as traded, from before the earlier of the two dates to the count's filing, the price's own included.
    A filing may restate its count for a split made after the balance sheet and before the
    filing, so a split-like move there is harmless only if the count did not move with it.
    A large move between the two dates is no split if the company's count was steady across it.
    """
    first, last = sorted((count.day, price_day))
    known = max((d for d in closes if d <= first), default=None)
    if known is None:
        raise Unknown(f"no price on or before {first} is known, so a share split between the share count of "
                      f"{count.day} and the price of {price_day} cannot be ruled out")
    moves = split_like_moves({d: price for d, price in closes.items() if d >= known})
    crossed = [(a, b) for a, b in moves if b > first and a < last]
    if crossed and not _count_held_steady(count, counts, price_day, crossed):
        raise Unknown(f"the price moved between {crossed[0][0]} and {crossed[0][1]} as a share split would move it, so the "
                      f"share count of {count.day} may not fit the price of {price_day}")
    if len(moves) == len(crossed) and max(closes) >= count.filed:
        return
    # A count after the price's day may itself follow the split.
    before = [c for c in counts if 0 < (count.day - c.day).days <= _PREVIOUS_COUNT_DAYS and c.day <= price_day]
    previous = max(before, key=lambda c: c.day, default=None)
    if previous is None or abs(count.shares / previous.shares - 1) > STEADY_COUNT:
        raise Unknown(f"a share split between {count.day} and the filing of its share count cannot be ruled out")


def _cap(close: Decimal, count: ShareCount, splits: list) -> Decimal:
    return close * count.shares * split_factor_after(splits, count.day)


def _whole_dollars(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _count_detail(count: ShareCount, splits: list) -> dict:
    return {"as_of": count.day, "shares": count.shares, "source": count.source,
            "split_factor_to_today": split_factor_after(splits, count.day)}


def on_date(day: date, closes: dict, counts: list, splits: list, source: str,
            lookback: int = PRICE_LOOKBACK_DAYS) -> dict:
    price_day, close = close_on_or_before(closes, day, lookback)
    count = count_on_or_before(counts, day)
    return {
        "value": _whole_dollars(_cap(close, count, splits)),
        "date": day,
        "price": {"date": price_day, "close": close, "source": source},
        "shares": _count_detail(count, splits),
    }


def _average(points: list, counts: list, splits: list, window: dict, source: str) -> dict:
    caps, used = [], {}
    for day, close in points:
        count = count_on_or_before(counts, day)
        caps.append(_cap(close, count, splits))
        used[count.day] = count
    return {
        "value": _whole_dollars(sum(caps, Decimal("0")) / len(caps)),
        "window": {**window, "points": len(caps), "first": points[0][0], "last": points[-1][0]},
        "price": {"source": source},
        "shares": [_count_detail(c, splits) for _, c in sorted(used.items())],
        "splits": [{"ex_date": s.day, "ratio": s.ratio} for s in splits
                   if s.day > min(used) and s.day <= points[-1][0]],
    }


def month_start(day: date, months_back: int) -> date:
    index = day.year * 12 + day.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def month_end_average(today: date, months: int, closes: dict, counts: list, splits: list, source: str) -> dict:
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
            raise Unknown(f"no close in {start:%Y-%m}")
    if not points:
        raise Unknown(f"no close in the {months} months before {today:%Y-%m}")
    window = {"frequency": "month-end", "months": months,
              "start": month_start(today, months), "end": month_start(today, 0) - timedelta(days=1)}
    return _average(points, counts, splits, window, source)


def daily_average(today: date, start: date, closes: dict, counts: list, splits: list, source: str) -> dict:
    """Average over every close from `start` to the day before `today`; the history must reach back to `start`."""
    days = sorted(d for d in closes if start <= d < today)
    if not days or (days[0] - start).days > PRICE_LOOKBACK_DAYS:
        raise Unknown(f"the price history does not reach back to {start}")
    window = {"frequency": "daily", "start": start, "end": today - timedelta(days=1)}
    return _average([(d, closes[d]) for d in days], counts, splits, window, source)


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
    return (f"Market cap ({method}): {basis['value']} on {basis['date']} = price {price['close']} on {price['date']} ({price['source']}) "
            f"x {shares['shares']} shares as of {shares['as_of']} ({shares['source']}) "
            f"x split factor {shares['split_factor_to_today']}.")
