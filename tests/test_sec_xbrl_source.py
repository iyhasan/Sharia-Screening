import json
from decimal import Decimal
from pathlib import Path

from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FIXTURES = Path(__file__).parent / "fixtures"


def financials_for(payload):
    source = SecXbrlSource(user_agent="sharia-screener tests")
    source.get_company_facts = lambda ticker: payload
    return source.get_financials("TEST")


def fixture(name):
    return json.loads((FIXTURES / f"sec_companyfacts_{name}.json").read_text())


def test_latest_10q_quarter_is_not_used_as_annual_revenue():
    # MSFT's latest filing is the Q1 FY2027 10-Q (quarter to 2026-09-30).
    fin = financials_for(fixture("msft"))
    assert fin["total_income"] == Decimal("331839000000")
    assert "income FY 2025-07-01 to 2026-06-30" in fin["as_of"]
    assert "balance sheet 2026-09-30" in fin["as_of"]
    assert fin["total_assets"] == Decimal("779403000000")


def test_balance_sheet_items_share_one_date():
    payload = {"facts": {"us-gaap": {
        "Assets": {"units": {"USD": [{"end": "2026-06-30", "val": 1000, "form": "10-K", "fp": "FY"}]}},
        "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [
            {"end": "2025-06-30", "val": 300, "form": "10-K", "fp": "FY"},
        ]}},
    }}}
    fin = financials_for(payload)
    assert fin["total_assets"] == Decimal("1000")
    assert fin["cash_equivalents"] is None


def instant(end, val):
    return {"end": end, "val": val, "form": "10-K", "fp": "FY", "filed": "2026-08-01"}


def annual(start, end, val):
    return {"start": start, "end": end, "val": val, "form": "10-K", "fp": "FY", "filed": "2026-08-01"}


def gaap_payload(**tags):
    gaap = {"Assets": {"units": {"USD": [instant("2026-06-30", 10000)]}}}
    gaap.update({tag: {"units": {"USD": entries}} for tag, entries in tags.items()})
    return {"facts": {"us-gaap": gaap}}


def test_long_term_debt_current_portion_not_double_counted():
    # AAPL 2026-09-26: LongTermDebt 78,114m includes LongTermDebtCurrent 9,906m; plus commercial paper 1,997m.
    assert financials_for(fixture("aapl"))["interest_bearing_debt"] == Decimal("80111000000")


def test_stale_debt_tag_ignored():
    payload = gaap_payload(
        LongTermDebt=[instant("2026-06-30", 500)],
        ShortTermBorrowings=[instant("2019-06-30", 70)],
    )
    assert financials_for(payload)["interest_bearing_debt"] == Decimal("500")
    # MSFT last tagged ShortTermBorrowings in 2018.
    assert financials_for(fixture("msft"))["interest_bearing_debt"] == Decimal("35481000000")


def test_debt_current_replaces_its_components():
    payload = gaap_payload(
        DebtCurrent=[instant("2026-06-30", 50)],
        LongTermDebt=[instant("2026-06-30", 200)],
        LongTermDebtCurrent=[instant("2026-06-30", 30)],
        ShortTermBorrowings=[instant("2026-06-30", 20)],
    )
    assert financials_for(payload)["interest_bearing_debt"] == Decimal("220")


def test_debt_current_without_noncurrent_split_is_undetermined():
    payload = gaap_payload(DebtCurrent=[instant("2026-06-30", 50)], LongTermDebt=[instant("2026-06-30", 200)])
    assert financials_for(payload)["interest_bearing_debt"] is None


def test_interest_income_uses_most_inclusive_tag_for_the_annual_period():
    payload = gaap_payload(
        Revenues=[annual("2025-07-01", "2026-06-30", 5000)],
        InterestAndDividendIncomeOperating=[annual("2025-07-01", "2026-06-30", 100)],
        InterestIncome=[annual("2025-07-01", "2026-06-30", 80)],
        InvestmentIncomeInterest=[annual("2024-07-01", "2025-06-30", 60)],
    )
    assert financials_for(payload)["interest_income"] == Decimal("100")


def test_shares_outstanding_read_from_dei():
    # Cover page of MSFT's 10-Q for the quarter to 2026-09-30.
    assert financials_for(fixture("msft"))["shares_outstanding"] == Decimal("7426194552")
    assert financials_for(fixture("aapl"))["shares_outstanding"] == Decimal("14532182000")
