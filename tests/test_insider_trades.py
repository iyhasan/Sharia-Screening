"""Form 4 prices: used only when newer than every close, for a company with one ticker, near a real close."""
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener.datasources.sec_prices import SecPriceSource
from test_sec_prices import FakeSec, _fails

DAY = date(2026, 9, 30)


def _form(*trades, symbol="ACME"):
    rows = "".join(
        f"<nonDerivativeTransaction><securityTitle><value>{title}</value></securityTitle>"
        f"<transactionDate><value>{day}</value></transactionDate>"
        f"<transactionCoding><transactionCode>{code}</transactionCode></transactionCoding><transactionAmounts>"
        f"<transactionShares><value>{shares}</value></transactionShares>"
        f"<transactionPricePerShare>{price and f'<value>{price}</value>'}</transactionPricePerShare>"
        "</transactionAmounts></nonDerivativeTransaction>" for day, code, shares, price, title in trades)
    return (f"<ownershipDocument><issuer><issuerTradingSymbol>{symbol}</issuerTradingSymbol></issuer>"
            f"<nonDerivativeTable>{rows}</nonDerivativeTable></ownershipDocument>").encode()


def _trade(day="2026-09-30", code="S", shares="100", price="13", title="Common Stock"):
    return day, code, shares, price, title


class InsiderSec(FakeSec):
    SUBMISSIONS_URL = "submissions/{cik}"

    def __init__(self, forms, listed=("ACME",), fails=None):
        super().__init__(fails or _fails(("20260929", "X", "ACME", "12")), tickers=("ACME",))
        self.listed = list(listed)
        self.forms = [(filed, f"0-26-{n}", body) for n, (filed, body) in enumerate(forms)]
        for _, accession, body in self.forms:
            self.pages[f"https://www.sec.gov/Archives/edgar/data/1/{accession.replace('-', '')}/f.xml"] = body

    def _fetch_json(self, url):
        return {"tickers": self.listed, "filings": {"recent": {
            "form": ["4"] * len(self.forms), "filingDate": [f[0] for f in self.forms],
            "reportDate": ["2026-09-30"] * len(self.forms), "accessionNumber": [f[1] for f in self.forms],
            "primaryDocument": ["xslF345X06/f.xml"] * len(self.forms)}}}


def _price(tmp_path, *args, **kwargs):
    return SecPriceSource(InsiderSec(*args, **kwargs), tmp_path).close_on("ACME", DAY)


def test_a_newer_insider_trade_is_used_with_its_own_date(tmp_path):
    close = _price(tmp_path, [("2026-10-02", _form(_trade("2026-09-29", price="11"), _trade()))])
    assert (close.day, close.price) == (DAY, 13) and "Form 4 0-26-0" in close.source


def test_trades_of_one_day_are_averaged_by_shares_across_forms(tmp_path):
    close = _price(tmp_path, [("2026-10-02", _form(_trade(shares="300", price="12"))),
                              ("2026-10-01", _form(_trade(code="P", shares="100", price="14")))])
    assert close.price == Decimal("12.5")


@pytest.mark.parametrize("trade", [
    _trade(code="M"), _trade(code="A"), _trade(price=""), _trade(price="0"), _trade(title="Series A Preferred Stock"),
    _trade(title="Warrants to buy Common Stock"), _trade(day="2026-10-01"), _trade(day="2026-09-25"),
    _trade(price="40"),  # far from the market's close: a private sale or another class
])
def test_other_transactions_leave_the_last_close(tmp_path, trade):
    assert _price(tmp_path, [("2026-10-02", _form(trade))]).day == date(2026, 9, 28)


def test_another_symbol_or_a_company_with_two_tickers_leaves_the_last_close(tmp_path):
    other = [("2026-10-02", _form(_trade(), symbol="OTHR"))]
    assert _price(tmp_path / "a", other).day == date(2026, 9, 28)
    assert _price(tmp_path / "b", [("2026-10-02", _form(_trade()))], listed=("ACME", "ACME-B")).day == date(2026, 9, 28)


def test_a_close_on_the_day_wins_over_an_insider_trade(tmp_path):
    fails = _fails(("20261001", "X", "ACME", "12"))
    assert _price(tmp_path, [("2026-10-02", _form(_trade()))], fails=fails).price == 12
