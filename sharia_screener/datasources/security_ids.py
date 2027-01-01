"""The SEC ticker of a security known by its CUSIP or ISIN. docs/ETFS.md.

The SEC's fails-to-deliver files give the CUSIP and symbol of each security in them, and its
ticker list gives the company. A name never decides: "Eli Lilly & Co" is also how a fund
names an old Lilly payment right.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sharia_screener.datasources.fund_holdings import FundHoldings
from sharia_screener.datasources.sec_prices import _FAILS_FILE, FAILS_PAGE, SecPriceSource, _symbols
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.market_cap_history import Unknown

# Four months: long enough for a rarely failing stock, short enough that symbols are current.
_HALVES_READ = 8
# Broad funds whose reports give both numbers for a share that others list by ISIN alone.
_REFERENCE_FUNDS = ("VTI", "QQQ")


@dataclass(frozen=True)
class SecurityId:
    ticker: str
    cik: str
    source: str


class SecurityIds:
    def __init__(self, sec, funds: Optional[FundHoldings] = None, prices: Optional[SecPriceSource] = None):
        self.sec = sec
        self.funds = funds or FundHoldings(sec)
        self.prices = prices or SecPriceSource(sec)
        self._seen: Optional[tuple] = None
        self._spelled: Optional[dict] = None
        self._cusips: Optional[dict] = None

    def find(self, cusip: str, isin: str) -> SecurityId:
        """The security's ticker, or Unknown with the reason."""
        source = "SEC fails-to-deliver data"
        if not cusip and isin[:2] in ("US", "CA"):
            cusip = isin[2:11]  # a US or Canadian ISIN is the CUSIP between a country and a check digit
        elif not cusip and isin:
            cusip = self._cusip_of(isin)
            source += f", by the CUSIP another fund's Form N-PORT gives for {isin}"
        if not cusip:
            raise Unknown("the filing gives no CUSIP, and no official source read links the holding to one")
        symbol = self._symbol(cusip)
        tickers = self._tickers().get(symbol, {})
        if not tickers:
            raise Unknown(f"CUSIP {cusip} trades as {symbol}, which is not in the SEC's current ticker list")
        if len(set(tickers.values())) > 1:
            raise Unknown(f"{symbol} may stand for {' or '.join(sorted(tickers))}")
        ticker = symbol if symbol in tickers else min(tickers)
        return SecurityId(ticker, tickers[ticker], source)

    def _symbol(self, cusip: str) -> str:
        by_cusip, by_symbol = self._fails()
        if cusip not in by_cusip:
            raise Unknown(f"CUSIP {cusip} is not in the SEC's recent fails-to-deliver files")
        _, symbols = by_cusip[cusip]
        if len(symbols) > 1:
            raise Unknown(f"CUSIP {cusip} has several symbols: {', '.join(sorted(symbols))}")
        symbol = next(iter(symbols))
        # The first six characters name the issuer. A symbol since passed to another issuer
        # would give that company's ruling.
        if {c[:6] for c in by_symbol[symbol][1]} != {cusip[:6]}:
            raise Unknown(f"{symbol} has since been used for a security of another CUSIP issuer than {cusip}")
        return symbol

    def _fails(self) -> tuple:
        """{CUSIP: (last day, symbols that day)} and {symbol: (last day, CUSIPs that day)}."""
        if self._seen is None:
            names = sorted({half for _, half in self.prices._links(FAILS_PAGE, _FAILS_FILE)}, reverse=True)
            if not names:
                raise UpstreamDataError("The SEC's fails-to-deliver page lists no files")
            by_cusip, by_symbol = {}, {}
            for name in names[:_HALVES_READ]:
                for symbol, rows in self.prices._fails_file(name)["rows"].items():
                    for day, cusip, _ in self.prices._fails_rows(rows):
                        _note(by_cusip, cusip, day, symbol)
                        _note(by_symbol, symbol, day, cusip)
            self._seen = by_cusip, by_symbol
        return self._seen

    def _tickers(self) -> dict:
        """{a way to write a symbol: {SEC ticker: CIK}}; the files write BRK-B as BRKB."""
        if self._spelled is None:
            self._spelled = {}
            for ticker, cik in self.sec._ticker_map_data().items():
                for symbol in _symbols(ticker):
                    self._spelled.setdefault(symbol, {})[ticker] = cik
        return self._spelled

    def _cusip_of(self, isin: str) -> str:
        if self._cusips is None:
            found: dict = {}
            for fund in _REFERENCE_FUNDS:
                try:
                    holdings = self.funds.latest(fund).holdings
                except UpstreamDataError:
                    continue  # one source fewer: the holdings only it could match stay unknown
                for h in holdings:
                    if h.cusip and h.isin:
                        found.setdefault(h.isin, set()).add(h.cusip)
            self._cusips = {isin: next(iter(c)) for isin, c in found.items() if len(c) == 1}
        return self._cusips.get(isin, "")


def _note(seen: dict, key: str, day, value: str) -> None:
    last, values = seen.get(key, (None, set()))
    if last is None or day > last:
        seen[key] = day, {value}
    elif day == last:
        values.add(value)
