"""Statements printed as tables in an IPO prospectus (datasources/prospectus.py)."""
from decimal import Decimal as D

import pytest

from sharia_screener.datasources import prospectus
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource


def table(*rows):
    def cells(row):
        label, *figures = row
        return f"<td>{label}</td>" + "".join(f"<td>$</td><td>{f}</td>" for f in figures)
    return "<table>" + "".join(f"<tr>{cells(r)}</tr>" for r in rows) + "</table>"


PERIODS = ("", "December 31, 2025", "September 30, 2026")
ASSETS = [("Assets",), ("Cash and cash equivalents", "100", "200"), ("Short-term investments", "20", "50"),
          ("Property and equipment, net", "30", "60"), ("Goodwill", "&mdash;", "40"), ("Total assets", "150", "350")]
OWED = [("Liabilities",), ("Accounts payable", "20", "30"), ("Convertible notes payable", "50", "90"),
        ("Operating lease liabilities", "10", "10"), ("Total liabilities", "80", "130")]
EQUITY = [("Total stockholders&rsquo; equity", "70", "220"),
          ("Total liabilities and stockholders&rsquo; equity", "150", "350")]
YEARS = ("", "Year Ended December 31, 2025", "Nine Months Ended September 30, 2026")
INCOME = [("Revenue", "1,000", "2,000"), ("Operating loss", "(300)", "(10)"), ("Interest income", "90", "80"),
          ("Net loss", "(210)", "70")]


def balance(assets=ASSETS, owed=OWED, equity=EQUITY, title="Example Inc. Consolidated Balance Sheets (In millions)"):
    return f"<p>{title}</p>" + table(PERIODS, *assets, *owed, *equity)


def income(rows=INCOME, title="Example Inc. Consolidated Statements of Operations (In millions)"):
    return f"<p>{title}</p>" + table(YEARS, *rows)


def read(html):
    return prospectus.figures(html, "SEC 424B4 x")


def test_the_latest_balance_sheet_and_the_latest_full_year_are_read():
    f = read(balance() + income())
    assert (f["balance_sheet_date"], f["income_period_start"], f["income_period_end"]) == ("2026-09-30", "2025-01-01", "2025-12-31")
    assert (f["total_assets"], f["cash_equivalents"], f["interest_bearing_securities"]) == (D("350e6"), D("200e6"), D("50e6"))
    assert (f["interest_bearing_debt"], f["tangible_assets"], f["finance_leases"]) == (D("90e6"), D("60e6"), 0)
    assert (f["total_income"], f["interest_income_detail"]["value"], f["statement_currency"]) == (D("1000e6"), D("90e6"), "USD")
    assert not f["interest_income_detail"]["operating"]


def test_a_misprinted_or_missed_line_leaves_the_balance_sheet_unknown():
    f = read(balance(owed=[r for r in OWED if r[0] != "Convertible notes payable"]) + income())
    assert f["interest_bearing_debt"] is None and "do not add up" in f["debt_problem"]
    assert f["cash_equivalents"] is None and f.get("tangible_assets") is None


@pytest.mark.parametrize("label", ["Other noncurrent liabilities", "Zebra obligations"])
def test_a_line_that_may_hold_debt_gives_a_range(label):
    f = read(balance(owed=[(label, *r[1:]) if r[0] == "Accounts payable" else r for r in OWED]))
    assert f["interest_bearing_debt"] is None
    assert f["ranges"]["interest_bearing_debt"][:2] == (D("90e6"), D("120e6"))


def test_statements_of_a_bought_business_are_not_the_companys():
    def times(rows, n):
        return [(r[0], *(f"{int(v.strip('()').replace(',', '')) * n}" if v[0] in "(0123456789" else v for v in r[1:])) for r in rows]
    other = balance(times(ASSETS, 9), times(OWED, 9), times(EQUITY, 9), "Bought LLC Consolidated Balance Sheets (In millions)")
    f = read(balance() + other + income(times(INCOME, 9), "Bought LLC Consolidated Statements of Operations (In millions)"))
    assert f["total_assets"] == D("350e6") and f["total_income"] is None


def test_a_sheet_continued_on_the_next_page_is_joined():
    html = "<p>Consolidated Balance Sheets (In millions)</p>" + table(PERIODS, *ASSETS, *OWED) + table(PERIODS, *EQUITY)
    assert read(html)["interest_bearing_debt"] == D("90e6")


def test_pro_forma_columns_are_never_read():
    heads = ("", "As of September 30, 2026 Actual", "As of September 30, 2026 Pro Forma")
    f = read("<p>Consolidated Balance Sheets (In millions)</p>" + table(heads, *ASSETS, *OWED, *EQUITY))
    assert f["total_assets"] == D("150e6")


def test_interest_mixed_with_other_income_is_unknown():
    rows = [("Interest and other income", *r[1:]) if r[0] == "Interest income" else r for r in INCOME]
    detail = read(balance() + income(rows))["interest_income_detail"]
    assert detail["value"] is None and "Interest and other income 90000000" in detail["notes"][0]


def test_an_unnamed_currency_or_two_of_them_is_not_guessed():
    f = read(balance(title="Consolidated Balance Sheets (In millions of euros and Swiss francs)"))
    assert f["statement_currency"] is None


@pytest.mark.parametrize("forms, used", [(["8-K", "424B4"], True), (["10-Q", "424B4"], False), (["20-F", "424B4"], False), (["8-K"], False)])
def test_only_a_company_without_a_report_is_read_from_its_prospectus(monkeypatch, forms, used):
    sec = SecXbrlSource("test")
    recent = {"form": forms, "accessionNumber": ["1-2-3"] * 9, "primaryDocument": ["a.htm"] * 9, "filingDate": ["2026-11-19"] * 9}
    monkeypatch.setattr(sec, "_ticker_map", {"NEW": "0000000001"})
    monkeypatch.setattr(sec, "_fetch_json", lambda url: {"filings": {"recent": recent}})
    monkeypatch.setattr(sec, "_fetch_bytes", lambda url: (balance() + income()).encode())
    found = prospectus.latest(sec, "NEW")
    assert bool(found) is used
    if used:
        assert "SEC 424B4 1-2-3 of 2026-11-19" in found["debt_notes"][0]


def test_a_supplement_without_statements_is_passed_over(monkeypatch):
    sec = SecXbrlSource("test")
    recent = {"form": ["424B3", "424B4"], "accessionNumber": ["9", "8"], "primaryDocument": ["s.htm", "p.htm"], "filingDate": ["2026-11-20"] * 2}
    monkeypatch.setattr(sec, "_ticker_map", {"NEW": "0000000001"})
    monkeypatch.setattr(sec, "_fetch_json", lambda url: {"filings": {"recent": recent}})
    monkeypatch.setattr(sec, "_fetch_bytes", lambda url: (balance() if url.endswith("p.htm") else "<p>Supplement</p>").encode())
    assert "424B4 8" in prospectus.latest(sec, "NEW")["debt_notes"][0]
