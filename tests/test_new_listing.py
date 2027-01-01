"""The market cap of a company that listed after its balance sheet (datasources/new_listing.py).

The wording is that of real 2026 filings (ANT, LIS, WWB), shortened."""
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from sharia_screener import market_cap_history as history
from sharia_screener.datasources import new_listing
from sharia_screener.datasources.market_cap_source import MarketCapSource
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

OPTION = "if the underwriters exercise their option to purchase additional shares of Class A common stock in full"
ANT = (
    "The initial public offering price per share is $ 83.00 . We are offering 980,000,000 shares of our Class A common stock. "
    "The underwriters have an option to purchase up to an additional 147,000,000 shares of Class A common stock. "
    f"Class A common stock to be outstanding after this offering 7,583,103,996 shares (or 7,730,103,996 shares {OPTION}) "
    "Class N common stock to be outstanding after this offering 5,636,538,278 shares "
    "Class T common stock to be outstanding after this offering 1 share "
    f"Class A, Class N, and Class T common stock to be outstanding after this offering 13,219,642,275 shares (or 13,366,642,275 shares {OPTION}) "
    "The rights of the holders of Class A common stock and Class N common stock are identical, except with respect to voting and conversion. "
    "Our Class T common stock, Class F common stock, and Class E common stock are not entitled to receive dividends. "
    "These shares are not considered outstanding for accounting purposes while held by our wholly owned subsidiary. "
    "In 2026 we contributed 846,840,960 shares of our Class N common stock to Example LLC, our wholly owned subsidiary.")
ANT_CLOSED = (
    'On November 20, 2026, the Company completed its IPO of 1,127,000,000 shares of Class A Common Stock, at an offering price of '
    '$83.00 per share (the &#8220;IPO Price&#8221;), which includes the exercise in full by the underwriters of their option to '
    'purchase from the Company an additional 147,000,000 shares.')
LIS = ("The initial public offering price of our common stock is $6.00 per share. 3,100,000 shares of common stock. The underwriters may "
       "buy an additional 465,000 shares. The number of shares of our common stock to be outstanding upon completion of this offering "
       "will be 74,811,408 shares, which is based on 71,711,408 shares.")
LIS_CLOSED = ('As reported, on December 17, 2026, Example Inc. (the "Company") consummated its initial public offering (the "Offering") of '
              'an aggregate of 3,100,000 shares of common stock, at a price of $6.00 per share. On December 29, 2026, the underwriters '
              'exercised the option in full.')
WWB = ("The initial public offering price per common share is $17.00. We are offering 10,294,117 common shares. Total common shares to be "
       "outstanding immediately after the offering and concurrent private placement 58,038,748 common shares (or 59,582,865 common shares "
       "if the underwriters exercise in full their option to purchase an additional 1,544,117 common shares)")
WWB_CLOSED = ('On November 16, 2026, Example AG (the "Company") closed its initial public offering ("IPO") of 11,838,234 common shares, '
              "including the full exercise of the underwriters' option to purchase additional 1,544,117 common shares, at a public "
              'offering price of $17.00 per share.')


def read(prospectus, closing):
    return new_listing.read(prospectus, closing, "SEC 424B4 p", "SEC 8-K c", date(2026, 12, 31))


@pytest.mark.parametrize("prospectus, closing, day, price, shares", [
    (ANT, ANT_CLOSED, date(2026, 11, 20), "83.00", 13_366_642_274 - 846_840_960),
    # The option was taken up after the closing, so the shares of that day are those without it.
    (LIS, LIS_CLOSED, date(2026, 12, 17), "6.00", 74_811_408),
    (WWB, WWB_CLOSED, date(2026, 11, 16), "17.00", 59_582_865),
])
def test_the_ipo_price_and_the_shares_of_the_closing_day(prospectus, closing, day, price, shares):
    found = read(prospectus, closing)
    assert (found.day, found.price, found.count.shares) == (day, D(price), shares)
    assert "SEC 424B4 p" in found.source and "SEC 8-K c" in found.source


@pytest.mark.parametrize("prospectus, closing, reason", [
    (ANT.replace("are identical, except with respect to voting and", "differ in"), ANT_CLOSED, "equal rights to profit"),
    (ANT.replace("except with respect to voting and", "except with respect to dividends, voting and"), ANT_CLOSED, "equal rights"),
    (ANT.replace("contributed 846,840,960", "contributed some"), ANT_CLOSED, "subsidiary"),
    (ANT.replace("5,636,538,278", "5,636,538,279"), ANT_CLOSED, "do not add up"),
    (ANT, ANT_CLOSED.replace("exercise in full", "partial exercise"), "do not match"),
    (ANT, ANT_CLOSED.replace("$83.00", "$84.00"), "different price"),
    (WWB, WWB_CLOSED.replace("11,838,234", "11,000,000"), "do not match"),
    (WWB + " Class B voting rights shares", WWB_CLOSED, "more than one class"),
    (WWB + " The initial public offering price per common share is $18.00.", WWB_CLOSED, "no single IPO price"),
    (WWB + " American Depositary Shares", WWB_CLOSED, "depositary"),
    (WWB.replace("to be outstanding", "sold"), WWB_CLOSED, "no share count"),
    (LIS + LIS.replace("74,811,408", "74,811,409"), LIS_CLOSED, "two different share counts"),
])
def test_anything_not_stated_plainly_is_unknown(prospectus, closing, reason):
    with pytest.raises(history.Unknown, match=reason):
        read(prospectus, closing)


def test_a_report_about_something_else_is_passed_over():
    assert read(WWB, "On November 16, 2026, the Company completed its offering of 11,838,234 common shares.") is None


class NoPrices:
    def close_on(self, ticker, day):
        raise history.Unknown("no price on that day")


def source(monkeypatch, rows):
    sec = SecXbrlSource(user_agent="test test@example.com")
    monkeypatch.setattr(sec, "_get_cik", lambda ticker: "0000000001")
    columns = zip(*rows)
    recent = dict(zip(("form", "accessionNumber", "primaryDocument", "filingDate"), map(list, columns)))
    monkeypatch.setattr(sec, "_fetch_json", lambda url, *a, **k: {"filings": {"recent": recent}})
    texts = {"p.htm": WWB, "c.htm": WWB_CLOSED}
    monkeypatch.setattr(sec, "_fetch_bytes", lambda url, *a, **k: texts[url.rsplit("/", 1)[1]].encode())
    return MarketCapSource(sec, None, NoPrices())


ROWS = [("6-K", "0-26-2", "c.htm", "2026-11-16"), ("424B4", "0-26-1", "p.htm", "2026-11-16")]


def cap(market, day=date(2026, 9, 30)):
    financials = SimpleNamespace(balance_sheet_date=day, share_classes=None)
    return market.market_cap("NEW", "statement_date", financials, date(2026, 12, 31))


def test_a_balance_sheet_older_than_the_ipo_takes_the_ipo_market_cap(monkeypatch):
    found = cap(source(monkeypatch, ROWS))
    assert (found["value"], found["date"], found["unknown_reason"]) == (D("1012908705"), date(2026, 11, 16), None)
    assert found["price"]["source"] == "IPO price, SEC 424B4 0-26-1 and SEC 6-K 0-26-2"


@pytest.mark.parametrize("rows, day", [
    ([("10-Q", "0-26-3", "q.htm", "2026-11-20")], date(2026, 9, 30)),
    (ROWS, date(2026, 11, 30)),
    (ROWS, date(2026, 3, 31)),
])
def test_without_an_ipo_in_the_120_days_after_the_first_reason_stands(monkeypatch, rows, day):
    found = cap(source(monkeypatch, rows), day)
    assert found["value"] is None and "share classes are not known" in found["unknown_reason"]
