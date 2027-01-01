"""Closing prices from the SEC's own published data. docs/PRICE-SOURCES.md.

Two datasets carry closes. The fails-to-deliver files list, for each settlement day, every
security with an undelivered trade and its closing price on the previous trading day. The
Form 13F data sets hold what each large investor held at a quarter's end, as a value and
a number of shares, and one divided by the other is that day's close.

Prices are as traded: nothing restates them for a later split, unlike a price vendor's
history. When neither dataset covers a day, the newest price before it is used and keeps its
own date: a close, or the price insiders traded at (Form 4) when that is newer.
"""
from __future__ import annotations

import csv
import io
import json
import re
import statistics
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Optional

from sharia_screener.datasources.insider_trades import newest_trade
from sharia_screener.datasources.kept_files import KeptFiles
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.market_cap_history import PRICE_MAX_AGE_DAYS, SPLIT_LIKE_MOVE, Unknown

FAILS_PAGE = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"
HOLDINGS_PAGE = "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets"
_FAILS_FILE = re.compile(r'href="([^"]*cnsfails(\d{6}[ab])[^"/]*\.zip)"')
_HOLDINGS_FILE = re.compile(r'href="([^"]*/(\d\d[a-z]{3}\d{4})-(\d\d[a-z]{3}\d{4})_form13f\.zip)"')

# A quarter-end price needs this many investors, and half of them within this of the middle one.
MIN_REPORTS = 5
AGREEMENT = 0.001
# Values are whole dollars, so a small holding gives a coarse price.
_MIN_SHARES = 1000

_FAILS_SOURCE = "SEC fails-to-deliver data (closing price on the previous day)"
_HOLDINGS_SOURCE = "SEC Form 13F data set (investors' reported value over shares at the quarter's end)"


@dataclass(frozen=True)
class Close:
    day: date
    price: Decimal
    source: str


def _nth_monday(year: int, month: int, nth: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(-first.weekday()) % 7 + 7 * (nth - 1))


def _bank_holidays(year: int) -> set:
    """Columbus Day and Veterans Day: stocks trade, but nothing settles."""
    veterans = date(year, 11, 11)
    observed = veterans + timedelta(days={5: -1, 6: 1}.get(veterans.weekday(), 0))
    # The exchanges trade on the 11th itself; a Saturday or Sunday holiday moves only the banks' day off.
    return {_nth_monday(year, 10, 2), observed}


def _halves(start: date, end: date) -> list:
    """The names of the half-month files covering two dates: '202609a' is 1-15 September."""
    names, day = [], start
    while day <= end:
        name = f"{day:%Y%m}" + ("a" if day.day <= 15 else "b")
        if name not in names:
            names.append(name)
        day += timedelta(days=1)
    return names


def _quarter_ends(day: date, oldest: date) -> list:
    """The quarter ends from `day` back to `oldest`, newest first."""
    days = (day - timedelta(days=n) for n in range((day - oldest).days + 1))
    return [d for d in days if d.month % 3 == 0 and (d + timedelta(days=1)).day == 1]


def _day(digits: str) -> date:
    return date(int(digits[:4]), int(digits[4:6]), int(digits[6:]))


def _symbols(ticker: str) -> set:
    ticker = ticker.upper()
    return {ticker} | {ticker.replace("-", mark) for mark in (".", "/", " ", "")}


class SecPriceSource:
    def __init__(self, sec, cache: Optional[Path] = None):
        self.sec = sec
        self.kept = KeptFiles(cache) if cache else sec.kept
        self._listed: dict = {}
        self._fails: dict = {}
        self._holdings: dict = {}

    def _links(self, page: str, pattern) -> list:
        if page not in self._listed:
            self._listed[page] = self.sec._fetch_bytes(page).decode("utf-8", "replace")
        return pattern.findall(self._listed[page])

    def _file(self, link: str) -> bytes:
        # A published file does not change, so it is read from the SEC once.
        name = "prices/" + link.rsplit("/", 1)[-1]
        body = self.kept.read(name)
        if body is None:
            body = self.sec._fetch_bytes(link if link.startswith("http") else "https://www.sec.gov" + link)
            if zipfile.is_zipfile(io.BytesIO(body)):
                self.kept.keep(name, body)
        return body

    def _fails_file(self, name: str) -> Optional[dict]:
        """{"days": settlement days, "rows": {symbol: text for `_fails_rows`}}, or None if not published."""
        if name not in self._fails:
            link = next((url for url, half in self._links(FAILS_PAGE, _FAILS_FILE) if half == name), None)
            self._fails[name] = link and self._read_fails(self._file(link), name)
        return self._fails[name]

    @staticmethod
    def _read_fails(body: bytes, name: str) -> dict:
        try:
            archive = zipfile.ZipFile(io.BytesIO(body))
            days, rows = {}, {}
            with archive.open(archive.namelist()[0]) as lines:
                for line in io.TextIOWrapper(lines, "latin-1"):
                    cells = line.rstrip("\n").split("|")
                    if len(cells) < 6:
                        continue
                    if cells[0] not in days:
                        if not re.fullmatch(r"\d{8}", cells[0]):
                            continue
                        days[cells[0]] = _day(cells[0])
                    # A file holds tens of thousands of prices and a lookup reads about ten files for one
                    # stock. One string per symbol takes a fraction of the memory of a tuple per price.
                    symbol, row = cells[2].strip().upper(), f"{cells[0]}|{cells[1].strip().upper()}|{cells[-1]}"
                    rows[symbol] = f"{rows[symbol]}\n{row}" if symbol in rows else row
        except (zipfile.BadZipFile, IndexError) as exc:
            raise UpstreamDataError(f"SEC fails-to-deliver file {name} could not be read") from exc
        return {"days": set(days.values()), "rows": rows}

    @staticmethod
    def _fails_rows(text: str) -> list:
        """[(settlement day, CUSIP, price as printed)] of one symbol in one file."""
        cells = (row.split("|") for row in text.split("\n") if row)
        return [(_day(day), cusip, printed) for day, cusip, printed in cells]

    @staticmethod
    def _price(printed: str) -> Optional[Decimal]:
        try:
            return Decimal(printed.strip())
        except InvalidOperation:
            return None  # "." where the SEC has none

    def _observed(self, ticker: str, start: date, end: date) -> tuple[dict, set, set]:
        """({trading day: (price, CUSIP)}, every trading day seen, days with two securities under the symbol)."""
        names = _halves(start - timedelta(days=7), end + timedelta(days=7))
        files = {n: self._fails_file(n) for n in names}
        days = set().union(*(f["days"] for f in files.values() if f))
        trading = sorted(days | {h for y in range(start.year - 1, end.year + 2) for h in _bank_holidays(y)
                                 if h.weekday() < 5 and days and min(days) < h < max(days)})
        before = dict(zip(trading[1:], trading))
        seen: dict = {}
        for symbol in _symbols(ticker):
            for f in filter(None, files.values()):
                for day, cusip, printed in self._fails_rows(f["rows"].get(symbol, "")):
                    price = self._price(printed)
                    if price and day in before:
                        seen.setdefault(before[day], set()).add((price, cusip))
        # Two securities under one symbol on one day cannot be told apart.
        return ({d: next(iter(v)) for d, v in seen.items() if len(v) == 1}, set(trading),
                {d for d, v in seen.items() if len(v) > 1})

    def closes(self, ticker: str, start: date, end: date) -> dict:
        """{day: close} on the days the fails-to-deliver files cover, as traded."""
        self._check_symbol(ticker)
        seen, _, _ = self._observed(ticker, start, end)
        return {d: price for d, (price, _) in sorted(seen.items()) if start <= d <= end}

    def _check_symbol(self, ticker: str) -> None:
        # The files may drop the mark from BRK.B; if BRKB were another company its price would be taken.
        joined = ticker.upper().replace("-", "")
        if joined != ticker.upper() and self.sec._get_cik(joined):
            raise Unknown(f"{ticker.upper()} and {joined} are different securities the SEC's price files may not tell apart")

    def close_on(self, ticker: str, day: date) -> Close:
        """The newest price on or before `day`, at most PRICE_MAX_AGE_DAYS old, with its own date."""
        self._check_symbol(ticker)
        seen, trading, mixed = self._observed(ticker, day - timedelta(days=7), day + timedelta(days=7))
        last_open = max((d for d in trading if d <= day), default=None)
        # Without a later trading day on file, the newest one known may not be the last before `day`.
        if last_open in seen and max(trading) > day:
            best = Close(last_open, seen[last_open][0], _FAILS_SOURCE)
        else:
            seen, trading, mixed = self._observed(ticker, day - timedelta(days=PRICE_MAX_AGE_DAYS), day + timedelta(days=45))
            best = self._newest(ticker, day, seen, trading)
        until = day + timedelta(days=7)
        cusips = {cusip for d, (_, cusip) in seen.items() if best.day <= d <= until}
        if len(cusips) > 1 or any(best.day <= d <= until for d in mixed):
            raise Unknown(f"{ticker.upper()} stands for more than one security in the SEC's price files around {day}")
        return best

    def _newest(self, ticker: str, day: date, seen: dict, trading: set) -> Close:
        oldest = day - timedelta(days=PRICE_MAX_AGE_DAYS)
        on = max((d for d in seen if oldest <= d <= day), default=None)
        best = Close(on, seen[on][0], _FAILS_SOURCE) if on else None
        for quarter in _quarter_ends(day, oldest):
            closed = max((d for d in trading if quarter - timedelta(days=7) <= d <= quarter), default=quarter)
            if best and closed <= best.day:
                break
            price = self._holdings_price(quarter, {cusip for _, cusip in seen.values()})
            if price is not None:
                best = Close(closed, price, _HOLDINGS_SOURCE)
                break
        last_open = max((d for d in trading if d <= day), default=day)
        if best is None or best.day < last_open or max(trading, default=day) <= day:
            traded = newest_trade(self.sec, ticker, _symbols(ticker), best.day if best else oldest, day)
            if traded and self._near_a_close(traded, seen, best):
                best = Close(traded.day, traded.price, f"SEC Form 4 {traded.accession} (price of insiders' own trades)")
        if best is None:
            raise Unknown(f"the SEC's published data has no price for {ticker.upper()} on {day} "
                          f"or in the {PRICE_MAX_AGE_DAYS} days before")
        return best

    @staticmethod
    def _near_a_close(traded, seen: dict, best: Optional[Close]) -> bool:
        """A private sale, another class or a depositary-share ratio would put the price far from the market's."""
        closes = {**{d: price for d, (price, _) in seen.items()}, **({best.day: best.price} if best else {})}
        if not closes:
            return False
        nearest = min(closes, key=lambda d: abs(d - traded.day))
        down, up = SPLIT_LIKE_MOVE
        return down < traded.price / closes[nearest] < up

    def _holdings_price(self, quarter: date, cusips: set) -> Optional[Decimal]:
        if len(cusips) != 1:
            return None
        found = self._quarter(quarter).get(next(iter(cusips)))
        return Decimal(found) if found else None

    def _quarter(self, quarter: date) -> dict:
        """{CUSIP: price} at a quarter's end; the whole set is reduced once and kept."""
        if quarter not in self._holdings:
            name = f"prices/form13f-prices-{quarter}.json"
            kept = self.kept.read(name)
            if kept is None:
                link = self._holdings_link(quarter)
                if link is None:
                    return {}
                body = self.sec._fetch_bytes("https://www.sec.gov" + link)
                kept = json.dumps(_quarter_prices(body, quarter)).encode()
                self.kept.keep(name, kept)
            self._holdings[quarter] = json.loads(kept)
        return self._holdings[quarter]

    def _holdings_link(self, quarter: date) -> Optional[str]:
        # Reports are due 45 days after the quarter, so they are in the set that covers that day.
        due = quarter + timedelta(days=45)
        for link, first, last in self._links(HOLDINGS_PAGE, _HOLDINGS_FILE):
            start, end = (datetime.strptime(d, "%d%b%Y").date() for d in (first, last))
            if start <= due <= end:
                return link
        return None


def _quarter_prices(body: bytes, quarter: date) -> dict:
    try:
        archive = zipfile.ZipFile(io.BytesIO(body))
        names = {n.rsplit("/", 1)[-1].upper(): n for n in archive.namelist()}

        def rows(name):
            return csv.DictReader(io.TextIOWrapper(archive.open(names[name]), "utf-8", errors="replace"), delimiter="\t")

        wanted = quarter.strftime("%d-%b-%Y").upper()
        filings = {r["ACCESSION_NUMBER"] for r in rows("SUBMISSION.TSV") if r["PERIODOFREPORT"].upper() == wanted}
        prices: dict = {}
        for r in rows("INFOTABLE.TSV"):
            if r["ACCESSION_NUMBER"] not in filings or r["SSHPRNAMTTYPE"] != "SH" or r["PUTCALL"]:
                continue
            try:
                value, shares = float(r["VALUE"]), float(r["SSHPRNAMT"])
            except ValueError:
                continue
            if shares >= _MIN_SHARES and value > 0:
                prices.setdefault(r["CUSIP"].upper().zfill(9), []).append(value / shares)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise UpstreamDataError(f"SEC Form 13F data set for {quarter} could not be read") from exc
    agreed = {}
    for cusip, given in prices.items():
        middle = statistics.median(given)
        near = sum(abs(p / middle - 1) <= AGREEMENT for p in given)
        if len(given) >= MIN_REPORTS and near * 2 >= len(given):
            agreed[cusip] = f"{middle:.4f}"
    return agreed
