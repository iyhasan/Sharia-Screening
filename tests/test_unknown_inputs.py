"""An unknown input makes its screen unknown, and the verdict and purification carry it."""
import json
from dataclasses import asdict
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.cli import _decimal_to_str
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import CompanyProfile, Financials
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap

CLEAN = {
    "market_cap": Decimal("1000"),
    "interest_bearing_debt": Decimal("100"),
    "interest_bearing_deposits": Decimal("100"),
    "total_income": Decimal("1000"),
    "non_permissible_income": Decimal("10"),
    "total_assets": Decimal("1000"),
    "tangible_assets": Decimal("500"),
    "outstanding_shares": Decimal("100"),
    "deposit_components": {"interest_bearing_securities": Decimal("0")},
    "debt_components": {"finance_leases": Decimal("0")},
}
NO_INTEREST = "the SEC filing reports no interest income, so it is unknown, not 0"


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, reasons=None, **overrides):
        self.figures = {**CLEAN, **overrides}
        self.reasons = reasons or {}

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Clean Co", sector="Technology", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return Financials(**self.figures, as_of="2026-09-30", balance_sheet_date=date(2026, 9, 30), unknown_reasons=self.reasons)


def screen(provider, **kwargs):
    return ScreenEngine(provider).screen("T", fail_on_insufficient_data=False, **kwargs)


def statuses(result):
    return {name: s["status"] for name, s in result.screens.items()}


def test_unknown_interest_income_is_insufficient_data_never_compliant():
    result = screen(Stub({"non_permissible_income": NO_INTEREST}, non_permissible_income=None),
                    shares_held=Decimal("10"))

    assert (result.status, result.compliant) == ("insufficient_data", False)
    assert result.reason_codes == ["missing_required_data"]
    assert statuses(result) == {
        "debt": "pass", "deposits": "pass", "non_permissible_income": "unknown", "tangible_assets": "pass",
    }
    assert result.screens["non_permissible_income"]["reason"] == f"non_permissible_income unknown: {NO_INTEREST}"
    assert result.ratios["non_permissible_income_pct"] is None
    assert result.ratios["debt_to_market_cap"] == Decimal("0.1000")
    assert result.missing_inputs == ["non_permissible_income"]
    assert result.unknown_inputs == [{
        "input": "non_permissible_income",
        "reason": NO_INTEREST,
        "affects": ["non_permissible_income", "purification"],
    }]
    for method in result.methodologies.values():
        assert method["status"] == "insufficient_data" and method["compliant"] is False


def test_unknown_interest_income_gives_no_purification_amount_or_lower_bound():
    result = screen(Stub({"non_permissible_income": NO_INTEREST}, non_permissible_income=None),
                    shares_held=Decimal("10"))

    assert result.wash_percentage is None
    assert result.wash_amount_per_share is None
    assert result.investor_wash_amount is None
    assert result.purification == {
        "status": "unknown",
        "reason": f"non_permissible_income unknown: {NO_INTEREST}; no amount or lower bound is given",
    }


def test_a_failing_screen_stands_when_another_is_unknown():
    result = screen(Stub(non_permissible_income=None, tangible_assets=Decimal("100")))

    assert result.status == "non_compliant"
    assert result.reason_codes == ["tangible_assets_below_threshold"]
    assert statuses(result)["non_permissible_income"] == "unknown"
    assert result.missing_inputs == ["non_permissible_income"]
    assert result.purification["status"] == "not_applicable"


def test_unknown_deposits_leave_the_deposits_screen_unknown_in_both_methods():
    result = screen(Stub({"interest_bearing_deposits": "no cash figure"}, interest_bearing_deposits=None))

    assert result.status == "insufficient_data"
    for method in result.methodologies.values():
        assert method["screens"]["deposits"]["status"] == "unknown"
        assert method["screens"]["debt"]["status"] == "pass"
    assert result.ratios["interest_deposits_to_market_cap"] is None
    # Interest income is known, but compliance is not, so no amount is given.
    assert result.purification == {"status": "unknown", "reason": "compliance is not established"}
    assert result.wash_percentage is None


def test_unknown_deposits_with_excess_debt_is_non_compliant():
    result = screen(Stub(interest_bearing_deposits=None, interest_bearing_debt=Decimal("400")))

    assert result.status == "non_compliant"
    assert result.reason_codes == ["debt_ratio_exceeded"]
    assert statuses(result)["deposits"] == "unknown"


def test_unknown_share_count_gives_the_percentage_but_no_per_share_amount():
    result = screen(Stub(outstanding_shares=None), shares_held=Decimal("10"))

    assert result.status == "compliant"
    assert result.wash_percentage == Decimal("1.00")
    assert result.wash_amount_per_share is None and result.investor_wash_amount is None
    assert result.purification["status"] == "unknown"
    assert result.unknown_inputs[0]["affects"] == ["purification"]


@pytest.mark.parametrize("income, status, wash", [
    (Decimal("10"), "computed", Decimal("0.1000")),
    (Decimal("0"), "not_required", None),
])
def test_known_inputs_report_purification_status(income, status, wash):
    result = screen(Stub(non_permissible_income=income))

    assert result.status == "compliant"
    assert result.purification["status"] == status
    assert result.wash_amount_per_share == wash
    assert result.unknown_inputs == [] and result.missing_inputs == []
    assert set(statuses(result).values()) == {"pass"}


def test_unknown_input_raises_when_asked_to():
    with pytest.raises(UpstreamDataError, match=r"non_permissible_income \(the SEC filing") as excinfo:
        ScreenEngine(Stub({"non_permissible_income": NO_INTEREST}, non_permissible_income=None)).screen("T")
    assert excinfo.value.missing_inputs == ["non_permissible_income"]


def test_report_names_the_unknown_input_and_screen():
    report = screen(Stub({"non_permissible_income": NO_INTEREST}, non_permissible_income=None)).report

    assert report.startswith("T: insufficient data, compliance cannot be established.")
    assert f"UNKNOWN inputs: non_permissible_income ({NO_INTEREST})." in report
    assert "non_permissible_income UNKNOWN" in report
    assert "non_perm_income%=unknown" in report
    assert "Purification: unknown (" in report


def test_json_output_carries_screens_unknown_inputs_and_purification():
    result = screen(Stub(non_permissible_income=None))

    payload = json.loads(json.dumps(asdict(result), default=_decimal_to_str))

    assert payload["screens"]["non_permissible_income"] == {
        "status": "unknown",
        "ratio": None,
        "threshold": "0.05",
        "comparison": "maximum",
        "reason": "non_permissible_income unknown: not provided by the data source",
        "method": "total_assets_method",
    }
    assert payload["screens"]["debt"]["ratio"] == "0.1000"
    assert payload["unknown_inputs"][0]["input"] == "non_permissible_income"
    assert payload["purification"]["status"] == "unknown"


def test_no_debt_passes_whatever_the_unknown_market_cap_is():
    result = screen(Stub(market_cap=None, interest_bearing_debt=Decimal("0")))
    debt, deposits = (result.methodologies["market_cap_method"]["screens"][k] for k in ("debt", "deposits"))
    assert (debt["status"], debt["ratio"]) == ("pass", 0) and "any market cap" in debt["reason"]
    assert deposits["status"] == "unknown" and result.status == "insufficient_data"
