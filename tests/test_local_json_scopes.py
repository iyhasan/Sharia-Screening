"""A local file dates its market cap and states its securities, or the default leaves them unknown."""
import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from test_cli import COMPLIANT_PAYLOAD


def screen(rulings=None, **changes):
    company = COMPLIANT_PAYLOAD["companies"]["CLEAN"]
    financials = {k: v for k, v in {**company["financials"], **changes}.items() if v is not None}
    provider = LocalJsonProvider({"companies": {"T": {**company, "financials": financials}}})
    return ScreenEngine(provider, rulings=rulings).screen("T", fail_on_insufficient_data=False)


def test_a_market_cap_dated_to_the_balance_sheet_is_used():
    result = screen()
    assert result.status == "compliant"
    assert "Market cap (statement_date): 1000 on 2025-12-31, as given by the local file." in result.report


@pytest.mark.parametrize("dated, reason", [
    (None, "gives no market_cap_date"),
    ("2026-12-01", "is dated 2026-12-01, not the balance-sheet date 2025-12-31"),
    ("2025-12-23", "is dated 2025-12-23, not the balance-sheet date 2025-12-31"),
])
def test_any_other_market_cap_is_unknown(dated, reason):
    result = screen(market_cap_date=dated)
    assert result.status == "insufficient_data"
    assert reason in result.market_cap_basis["unknown_reason"]
    assert screen({"market_cap_date": "provider_current"}, market_cap_date=dated).status == "compliant"


def test_securities_are_added_to_cash_and_unknown_when_not_given():
    assert screen(interest_bearing_securities=201).reason_codes == ["deposit_ratio_exceeded"]
    assert screen(interest_bearing_securities=None).screens["deposits"]["status"] == "unknown"


def test_finance_leases_are_added_to_debt_and_unknown_when_not_given():
    assert screen(finance_leases=900).reason_codes == ["debt_ratio_exceeded"]
    assert screen(finance_leases=None).screens["debt"]["status"] == "unknown"
