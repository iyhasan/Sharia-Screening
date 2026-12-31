"""Income for a company with no annual report yet (owner ruling 2026-12-31)."""
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.datasources.sec_filing_source import Fact, Filing, SecFilingSource, revenue_by_axis
from test_range_decisions import Stub
from test_sec_xbrl_source import financials_for

NINE_MONTHS = ("2026-01-01", "2026-09-30")
QUARTER = ("2026-07-01", "2026-09-30")


def quarterly(start, end, val, form="10-Q"):
    return {"start": start, "end": end, "val": val, "form": form, "fp": "Q3", "filed": "2026-11-05"}


def new_company(revenue, interest=(), end="2026-09-30", annual=()):
    def usd(entries):
        return {"units": {"USD": list(entries)}}

    return {"facts": {"us-gaap": {
        "Assets": usd([{"end": end, "val": 10000, "form": "10-Q", "fp": "Q3", "filed": "2026-11-05"}, *annual]),
        "Revenues": usd(quarterly(*e) for e in revenue),
        "InvestmentIncomeInterest": usd(quarterly(*e) for e in interest),
    }}}


def test_the_longest_period_of_the_latest_10q_is_read_as_reported():
    fin = financials_for(new_company(
        [(*QUARTER, 400), (*NINE_MONTHS, 900), ("2026-01-01", "2026-06-30", 500), ("2025-01-01", "2025-09-30", 700)],
        [(*QUARTER, 9), (*NINE_MONTHS, 20)]))

    assert fin["total_income"] == Decimal("900")  # never scaled to 1,200
    assert (fin["income_period_start"], fin["income_period_end"]) == NINE_MONTHS
    assert fin["interest_income_detail"]["value"] == Decimal("20")
    assert fin["interest_income_detail"]["period"] == "9 months 2026-01-01 to 2026-09-30"


def test_interest_income_for_another_period_is_not_used():
    fin = financials_for(new_company([(*NINE_MONTHS, 900)], [(*QUARTER, 9)]))
    assert fin["interest_income_detail"]["value"] is None


@pytest.mark.parametrize("start, end, read", [
    ("2026-01-01", "2026-03-31", False),
    ("2026-01-01", "2026-06-24", False),  # 174 days
    ("2026-01-01", "2026-06-25", True),
    ("2026-01-04", "2026-07-04", True),  # 26 weeks
])
def test_at_least_six_months_are_needed(start, end, read):
    fin = financials_for(new_company([(start, end, 500)], end=end))
    assert (fin["total_income"] is not None) is read
    assert ("at least 6 are needed" in (fin["income_problem"] or "")) is not read


def test_any_annual_report_on_file_rules_the_quarterly_income_out():
    annual = {"end": "2025-12-31", "val": 8000, "form": "10-K", "fp": "FY", "filed": "2026-02-01"}
    fin = financials_for(new_company([(*NINE_MONTHS, 900)], annual=[annual]))
    assert (fin["total_income"], fin["income_problem"]) == (None, None)


def test_segment_revenue_is_read_for_the_same_months():
    axis = "us-gaap:StatementBusinessSegmentsAxis"

    def revenue(value, period, *dims):
        return Fact("us-gaap:Revenues", Decimal(value), "USD", *period, dims)

    filing = Filing("1", "a", "10-Q", "2026-09-30", "", (
        revenue(900, NINE_MONTHS), revenue(60, NINE_MONTHS, (axis, "x:BeerMember")),
        revenue(400, QUARTER), revenue(30, QUARTER, (axis, "x:BeerMember"))))

    totals, axes = revenue_by_axis(filing, NINE_MONTHS[0])
    assert totals == {Decimal(900)}
    assert list(axes[axis].values()) == [Decimal(60)]
    # An annual report is still read for its fiscal year, whatever start is given.
    assert revenue_by_axis(replace(filing, form="10-K"), NINE_MONTHS[0]) == (set(), {})


@pytest.mark.parametrize("forms, loaded", [
    (["10-Q", "S-1", "10-Q"], ("10-Q", "a0", "2026-09-30")),
    (["S-1", "424B4"], None),
])
def test_the_newest_10q_stands_in_until_an_annual_report_is_filed(forms, loaded):
    class Sec:
        def _get_cik(self, ticker):
            return "0000000001"

        def _fetch_json(self, url):
            return {"filings": {"recent": {
                "form": forms, "accessionNumber": [f"a{i}" for i in range(len(forms))],
                "reportDate": ["2026-09-30", "", "2026-06-30"][:len(forms)],
                "primaryDocument": ["x.htm"] * len(forms), "isXBRL": [1] * len(forms)}}}

    source = SecFilingSource(Sec())
    source._load = lambda cik, *row: row
    assert source.latest_filing("NEW") == loaded


def screen(rulings=None, start=date(2026, 1, 1), **changes):
    stub = Stub({}, **{"market_cap": 1000, **changes})
    stub.financials = replace(stub.financials, income_period_start=start)
    return ScreenEngine(stub, rulings=rulings or {}).screen("TEST", fail_on_insufficient_data=False)


def test_the_result_states_the_months_and_what_purification_covers():
    result = screen()
    assert (result.status, result.data_period["income_months"]) == ("compliant", 9)
    assert result.purification["covers"] == "9 months, 2026-01-01 to 2026-09-30; not a full year"


def test_a_full_year_says_nothing_about_months():
    result = screen(start=date(2025, 10, 1))
    assert result.data_period["income_months"] == 12
    assert "covers" not in result.purification


def test_annual_only_leaves_the_income_unknown():
    result = screen({"income_period": "annual_only"})
    assert result.status == "insufficient_data"
    assert {"total_income", "non_permissible_income"} <= set(result.missing_inputs)
    assert "income_period=annual_only" in result.screens["non_permissible_income"]["reason"]
