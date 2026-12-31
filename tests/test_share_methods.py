"""Purification per share under the equal-weight and normalized share counts."""
import json
from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.cli import _decimal_to_str
from sharia_screener.models import CompanyProfile, Financials, ShareClass, ShareClasses
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap

A, B = "us-gaap:CommonClassAMember", "us-gaap:CommonClassBMember"
# Berkshire-like: 500 Class A shares, each with the rights of 1,500 Class B shares.
BRK = [ShareClass(A, Decimal("500"), Decimal("1500")), ShareClass(B, Decimal("1500000"), Decimal("1"))]
NORMALIZED = Decimal("500") * 1500 + Decimal("1500000")  # 2,250,000 Class B equivalents


def financials(share_classes):
    return Financials(
        market_cap=Decimal("1000000000"), interest_bearing_debt=Decimal("10"),
        interest_bearing_deposits=Decimal("10"), total_income=Decimal("1000000"),
        non_permissible_income=Decimal("22500"), total_assets=Decimal("1000000"),
        tangible_assets=Decimal("900000"), outstanding_shares=Decimal("1500500"), as_of="2025-12-31", balance_sheet_date=date(2025, 12, 31),
        share_classes=share_classes, deposit_components={"interest_bearing_securities": Decimal("0")}, debt_components={"finance_leases": Decimal("0")},
    )


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, fin):
        self.fin = fin

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Holding Co", sector="Industrials", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return self.fin


def screen(fin, shares_held=None):
    return ScreenEngine(Stub(fin)).screen("BRK-B", shares_held=shares_held)


@pytest.mark.parametrize("member, weight, per_share", [
    (B, Decimal("1"), Decimal("0.0100")),  # 22,500 / 2,250,000
    (A, Decimal("1500"), Decimal("15.0000")),  # 1,500 times a Class B share
])
def test_normalized_wash_follows_the_screened_class_weight(member, weight, per_share):
    result = screen(financials(ShareClasses(BRK, NORMALIZED, member, weight)), shares_held=Decimal("10"))
    assert result.status == "compliant"
    normalized = result.share_count_methods["normalized"]
    assert (normalized["shares"], normalized["share_class"], normalized["class_weight"]) == (NORMALIZED, member, weight)
    assert normalized["wash_amount_per_share"] == per_share
    assert normalized["investor_wash_amount"] == per_share * 10


def test_equal_weight_is_the_headline_figure_and_counts_every_share_once():
    result = screen(financials(ShareClasses(BRK, NORMALIZED, B, Decimal("1"))), shares_held=Decimal("10"))
    equal = result.share_count_methods["equal_weight"]
    assert equal["shares"] == Decimal("1500500")
    assert equal["wash_amount_per_share"] == result.wash_amount_per_share == Decimal("0.0150")
    assert equal["investor_wash_amount"] == result.investor_wash_amount
    assert result.share_count_methods["classes"] == [
        {"member": A, "shares": Decimal("500"), "weight": Decimal("1500")},
        {"member": B, "shares": Decimal("1500000"), "weight": Decimal("1")},
    ]


def test_an_unknown_weight_leaves_normalized_unknown_not_equal_weight():
    problem = "no economic weight on file for us-gaap:CommonClassAMember"
    result = screen(financials(ShareClasses(BRK[:1], None, None, None, problem)))
    normalized = result.share_count_methods["normalized"]
    assert normalized["shares"] is None and normalized["wash_amount_per_share"] is None
    assert normalized["unknown_reason"] == problem
    assert f"normalized: unknown ({problem})" in result.report


def test_a_provider_without_class_detail_says_so():
    normalized = screen(financials(None)).share_count_methods["normalized"]
    assert normalized["unknown_reason"] == "the data provider gives no per-class share counts"


def test_no_wash_when_not_compliant_under_either_method():
    fin = replace(financials(ShareClasses(BRK, NORMALIZED, B, Decimal("1"))), tangible_assets=Decimal("1"))
    methods = screen(fin).share_count_methods
    assert methods["equal_weight"]["wash_amount_per_share"] is None
    assert methods["normalized"]["wash_amount_per_share"] is None
    assert methods["normalized"]["shares"] == NORMALIZED


def test_both_methods_reach_the_report_and_the_json():
    result = screen(financials(ShareClasses(BRK, NORMALIZED, B, Decimal("1"))))
    assert ("Shares, equal weight: 1500500 (wash per share 0.0150); normalized: 2250000 at weight 1 "
            f"for {B} (wash per share 0.0100).") in result.report
    payload = json.loads(json.dumps(asdict(result), default=_decimal_to_str))
    assert payload["share_count_methods"]["normalized"]["wash_amount_per_share"] == "0.0100"
    assert payload["share_count_methods"]["market_cap_basis"].startswith("company-wide market cap")


# Bug 6b24bd74b2a8db9df80a2195: rounding per share first scaled the error by the holding.
def plain(npi, shares):
    return replace(financials(None), non_permissible_income=Decimal(npi), outstanding_shares=Decimal(shares),
                   total_income=Decimal("100000000"))


@pytest.mark.parametrize("basis", ["equal_weight", "normalized"])
def test_investor_amount_is_rounded_once_from_the_exact_figure(basis):
    fin = replace(plain("1000000", "3000000"), share_classes=ShareClasses(
        [ShareClass(B, Decimal("3000000"), Decimal("1"))], Decimal("3000000"), B, Decimal("1")))
    result = screen(fin, shares_held=Decimal("1000000"))
    # 1,000,000 / 3,000,000 * 1,000,000 = 333,333.33...: not 333,300 from 0.3333 per share.
    assert result.share_count_methods[basis]["investor_wash_amount"] == Decimal("333333.3334")
    assert result.investor_wash_amount == Decimal("333333.3334")


def test_a_positive_amount_owed_is_never_shown_as_zero():
    result = screen(plain("1", "80000"), shares_held=Decimal("1000"))
    # Exact: 0.0000125 per share, 0.0125 for the holding.
    assert result.wash_amount_per_share == Decimal("0.0001")
    assert result.investor_wash_amount == Decimal("0.0125")
