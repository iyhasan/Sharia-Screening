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
