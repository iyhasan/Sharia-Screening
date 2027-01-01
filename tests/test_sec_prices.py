import io
import zipfile
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener.datasources import sec_prices
from sharia_screener.datasources.sec_prices import SecPriceSource
from sharia_screener.market_cap_history import Unknown


def _zip(files: dict) -> bytes:
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return body.getvalue()


class FakeSec:
    """Serves fails files given as {half: [(settlement day, CUSIP, symbol, price)]} and one 13F set."""

    def __init__(self, fails, holdings=None, tickers=()):
        self.pages = {
            sec_prices.FAILS_PAGE: "".join(f'<a href="/files/cnsfails{h}.zip">' for h in fails).encode(),
            sec_prices.HOLDINGS_PAGE: b'<a href="/files/01sep2026-30nov2026_form13f.zip">' if holdings else b"",
        }
        for half, rows in fails.items():
            lines = ["SETTLEMENT DATE|CUSIP|SYMBOL|QUANTITY (FAILS)|DESCRIPTION|PRICE"]
            lines += [f"{d}|{c}|{s}|10|NAME|{p}" for d, c, s, p in rows]
            self.pages[f"https://www.sec.gov/files/cnsfails{half}.zip"] = _zip({"f.txt": "\n".join(lines)})
        if holdings:
            info = "ACCESSION_NUMBER\tCUSIP\tVALUE\tSSHPRNAMT\tSSHPRNAMTTYPE\tPUTCALL\n" + "\n".join(
                f"{a}\t{c}\t{v}\t{n}\tSH\t{p}" for a, c, v, n, p in holdings)
            self.pages["https://www.sec.gov/files/01sep2026-30nov2026_form13f.zip"] = _zip({
                "SUBMISSION.tsv": "ACCESSION_NUMBER\tPERIODOFREPORT\nA\t30-SEP-2026\nOLD\t30-JUN-2026\n",
                "INFOTABLE.tsv": info})
        self.tickers, self.asked = tickers, []

    def _fetch_bytes(self, url):
        self.asked.append(url)
        return self.pages[url]

    def _get_cik(self, ticker):
        return "1" if ticker in self.tickers else None


DAYS = ["20260928", "20260929", "20260930", "20261001", "20261002"]


def _fails(*rows):
    # Another security on every day, so the files show which days settled.
    return {"202609b": [(d, "O", "OTHER", "1") for d in DAYS if d < "20261001"] + [r for r in rows if r[0] < "20261001"],
            "202610a": [(d, "O", "OTHER", "1") for d in DAYS if d > "20260930"] + [r for r in rows if r[0] > "20260930"]}


def _source(tmp_path, *args, **kwargs):
    return SecPriceSource(FakeSec(*args, **kwargs), tmp_path)


def test_a_price_belongs_to_the_trading_day_before_the_settlement_day(tmp_path):
    source = _source(tmp_path, _fails(("20261001", "X", "ACME", "12.50")))
    close = source.close_on("ACME", date(2026, 9, 30))
    assert (close.day, close.price) == (date(2026, 9, 30), Decimal("12.50"))


def test_a_later_price_is_never_used(tmp_path):
    source = _source(tmp_path, _fails(("20260930", "X", "ACME", "12.50")))
    with pytest.raises(Unknown, match="no price for ACME on 2026-09-28"):
        source.close_on("ACME", date(2026, 9, 28))


def test_the_newest_earlier_price_is_used_with_its_own_date(tmp_path):
    source = _source(tmp_path, _fails(("20260929", "X", "ACME", "12"), ("20260930", "X", "ACME", "12.50")))
    close = source.close_on("ACME", date(2026, 9, 30))
    assert (close.day, close.price) == (date(2026, 9, 29), Decimal("12.50"))


def test_a_price_older_than_the_limit_is_not_used(tmp_path):
    source = _source(tmp_path, _fails(("20260929", "X", "ACME", "12")))
    assert source.close_on("ACME", date(2027, 1, 26)).day == date(2026, 9, 28)
    with pytest.raises(Unknown, match="120 days"):
        source.close_on("ACME", date(2027, 1, 27))


def test_a_closed_market_takes_the_last_trading_day(tmp_path):
    source = _source(tmp_path, {"202609b": [("20260925", "O", "OTHER", "1"), ("20260928", "X", "ACME", "9")],
                                "202610a": [("20261001", "O", "OTHER", "1")]})
    assert source.close_on("ACME", date(2026, 9, 27)).day == date(2026, 9, 25)


def test_a_bank_holiday_is_still_a_trading_day(tmp_path):
    source = _source(tmp_path, {"202610a": [("20261009", "O", "OTHER", "1"), ("20261013", "X", "ACME", "7")],
                                "202610b": [("20261016", "O", "OTHER", "1")]})
    assert source.close_on("ACME", date(2026, 10, 12)).price == Decimal("7")


def test_a_missing_price_stays_missing(tmp_path):
    source = _source(tmp_path, _fails(("20260930", "X", "ACME", ".")))
    with pytest.raises(Unknown):
        source.close_on("ACME", date(2026, 9, 29))


def test_two_securities_under_one_symbol_are_unknown(tmp_path):
    source = _source(tmp_path, _fails(("20260930", "X", "ACME", "5"), ("20261002", "Y", "ACME", "50")))
    with pytest.raises(Unknown, match="more than one security"):
        source.close_on("ACME", date(2026, 9, 30))


def test_a_day_not_published_yet_takes_the_newest_published_price(tmp_path):
    source = _source(tmp_path, _fails(("20261001", "X", "ACME", "5")))
    assert source.close_on("ACME", date(2026, 10, 30)).day == date(2026, 9, 30)


def test_a_class_ticker_is_refused_when_its_joined_form_is_another_company(tmp_path):
    fails = _fails(("20261001", "X", "ABCD", "5"))
    assert _source(tmp_path, fails).close_on("ABC-D", date(2026, 9, 30)).price == Decimal("5")
    with pytest.raises(Unknown, match="different securities"):
        _source(tmp_path / "b", fails, tickers=("ABCD",)).close_on("ABC-D", date(2026, 9, 30))


CUSIP = "000000001"


def _held(price, count, accession="A", putcall=""):
    return [(accession, CUSIP, price * 1000, 1000, putcall)] * count


def test_investors_reports_give_the_quarter_end_close(tmp_path):
    fails = _fails(("20260930", CUSIP, "ACME", "19"))
    held = _held(20, 5) + _held(99, 9, "OLD") + _held(99, 9, putcall="Call")
    close = _source(tmp_path, fails, held).close_on("ACME", date(2026, 9, 30))
    assert close.price == 20 and "13F" in close.source


@pytest.mark.parametrize("held", [_held(20, 4), _held(20, 3) + _held(25, 2) + _held(30, 3)])
def test_too_few_or_disagreeing_reports_leave_the_earlier_close(tmp_path, held):
    source = _source(tmp_path, _fails(("20260930", CUSIP, "ACME", "19")), held)
    close = source.close_on("ACME", date(2026, 9, 30))
    assert (close.day, close.price) == (date(2026, 9, 29), 19)


def test_a_published_file_is_downloaded_once(tmp_path):
    fails = _fails(("20261001", "X", "ACME", "5"))
    _source(tmp_path, fails).close_on("ACME", date(2026, 9, 30))
    again = _source(tmp_path, fails)
    again.close_on("ACME", date(2026, 9, 30))
    assert again.sec.asked == [sec_prices.FAILS_PAGE]
