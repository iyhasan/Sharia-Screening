"""One currency per company, and its US dollar value at the statement date."""
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener.datasources import currency
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

DAY = "2025-12-31"


class Prices:
    def __init__(self, closes):
        self.closes, self.asked = closes, []

    def get_price_history(self, ticker, start, end):
        self.asked.append(ticker)
        return {d: c for d, c in self.closes.items() if start <= d <= end}, []


def entry(value, end=DAY, form="20-F", start=None):
    return {"val": value, "end": end, "form": form, "fp": "FY", "filed": "2026-04-01", **({"start": start} if start else {})}


def read(monkeypatch, us_gaap):
    source = SecXbrlSource(user_agent="Test test@example.com")
    monkeypatch.setattr(SecXbrlSource, "get_company_facts", lambda self, t: {"facts": {"us-gaap": us_gaap}})
    return source.get_financials("X")


@pytest.mark.parametrize("form", ["20-F", "40-F", "20-F/A"])
def test_a_foreign_annual_report_gives_the_income_year(monkeypatch, form):
    figures = read(monkeypatch, {
        "Assets": {"units": {"USD": [entry(900, form=form), entry(950, end="2026-06-30", form="6-K")]}},
        "Revenues": {"units": {"USD": [entry(400, form=form, start="2025-01-01"),
                                       {**entry(230, end="2026-06-30", form="6-K", start="2026-01-01"), "fp": "Q2"}]}},
    })
    assert (figures["total_income"], figures["income_period_end"]) == (Decimal("400"), DAY)
    assert (figures["total_assets"], figures["balance_sheet_date"]) == (Decimal("950"), "2026-06-30")


def test_a_full_year_on_a_6k_is_annual_but_a_half_year_is_not(monkeypatch):
    def revenue(form, start):
        return read(monkeypatch, {"Assets": {"units": {"CAD": [entry(900, form="6-K")]}},
                                  "Revenues": {"units": {"CAD": [entry(400, form=form, start=start)]}}})["total_income"]

    assert revenue("6-K", "2025-01-01") == Decimal("400")
    assert revenue("6-K", "2025-07-01") is None


def test_the_statements_own_currency_is_read_never_the_dollar_translation(monkeypatch):
    figures = read(monkeypatch, {
        "Assets": {"units": {"CNY": [entry(7000)], "USD": [entry(1000)]}},
        "Revenues": {"units": {"CNY": [entry(3500, start="2025-01-01")], "USD": [entry(500, start="2025-01-01")]}},
        # Translated only: no figure in the statements' currency, so none at all.
        "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [entry(100)]}},
    })
    assert figures["statement_currency"] == "CNY"
    assert (figures["total_assets"], figures["total_income"]) == (Decimal("7000"), Decimal("3500"))
    assert figures["cash_equivalents"] is None


def test_the_latest_period_decides_the_currency_and_an_unclear_one_reads_nothing(monkeypatch):
    changed = {"Assets": {"units": {"USD": [entry(10, end="2024-12-31")], "EUR": [entry(9)]}}}
    assert currency.statement_currency(changed) == "EUR"
    two = {"Assets": {"units": {"EUR": [entry(9)], "GBP": [entry(8)]}}}
    assert currency.statement_currency(two) is None
    assert read(monkeypatch, two)["total_assets"] is None


def test_a_us_filer_stays_in_dollars_beside_a_stray_unit():
    facts = {"Assets": {"units": {"USD": [entry(10, form="10-K")], "EUR": [entry(9, form="10-K")]}}}
    assert currency.statement_currency(facts) == "USD"


def test_the_rate_is_the_last_close_on_or_before_the_statement_date():
    yf = Prices({date(2025, 12, 30): Decimal("1.25"), date(2026, 1, 2): Decimal("9")})
    rate = currency.usd_rate(yf, "CAD", date(2025, 12, 31))
    assert yf.asked == ["CAD=X"]
    assert (rate.per_usd, rate.day, rate.problem) == (Decimal("1.25"), date(2025, 12, 30), None)
    figures = {"total_assets": Decimal("500"), "shares_outstanding": Decimal("10"),
               "interest_income_detail": {"value": Decimal("5"), "tag": "T"}, "balance_sheet_date": DAY}
    assert currency.to_usd(figures, rate) == {
        "total_assets": Decimal("400"), "shares_outstanding": Decimal("10"),
        "interest_income_detail": {"value": Decimal("4"), "tag": "T"}, "balance_sheet_date": DAY}


def test_without_a_close_near_the_date_there_is_no_rate():
    rate = currency.usd_rate(Prices({date(2025, 12, 1): Decimal("1.25")}), "CAD", date(2025, 12, 31))
    assert rate.per_usd is None and "no CAD=X close on 2025-12-31" in rate.problem

    class Down:
        def get_price_history(self, *args):
            raise UpstreamDataError("yfinance is down")

    assert currency.usd_rate(Down(), "CAD", date(2025, 12, 31)).problem == "yfinance is down"


def test_a_filing_keeps_only_the_statements_currency_and_non_money_units():
    def fact(unit):
        return Fact("us-gaap:Revenues", Decimal("1"), unit, "2025-01-01", DAY, ())

    filing = Filing("1", "a", "20-F", DAY, "", tuple(fact(u) for u in ("CNY", "USD", "shares", "pure")))
    assert [f.unit for f in currency.filing_in_one_currency(filing, "CNY").facts] == ["CNY", "shares", "pure"]
