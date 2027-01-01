"""The owner_lenient profile: named rights, and either base."""
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.datasources.named_rights import kind_of, named_rights
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.models import FigureRange
from test_range_decisions import Stub

D, END = Decimal, "2026-09-30"
FINITE, INDEFINITE = "us-gaap:FiniteLivedIntangibleAssetsNet", "us-gaap:IndefiniteLivedIntangibleAssetsExcludingGoodwill"
TOTAL = "us-gaap:IntangibleAssetsNetExcludingGoodwill"


def fact(concept, value, kind=None, unit="USD"):
    axis = concept.partition(":")[2].partition("LivedIntangible")[0]
    dims = ((f"us-gaap:{axis}LivedIntangibleAssetsByMajorClassAxis", kind),) if kind else ()
    return Fact(concept, D(value), unit, None, END, dims)


def rights(*facts):
    found = named_rights(Filing("1", "1-1", "10-Q", END, "url", facts))
    return found.low, found.high


def test_named_rights_count_and_customers_never_do():
    assert rights(
        fact(TOTAL, 100), fact(FINITE, 70), fact(INDEFINITE, 30),
        fact(FINITE, 40, "us-gaap:PatentsMember"), fact(FINITE, 20, "us-gaap:CustomerRelationshipsMember"),
        fact(FINITE, 10, "us-gaap:OtherIntangibleAssetsMember"), fact(INDEFINITE, 30, "us-gaap:TrademarksMember"),
    ) == (70, 80)


@pytest.mark.parametrize("facts, found", [
    ([], (0, 0)),
    ([fact(TOTAL, 100)], (0, 100)),
    ([fact(FINITE, 100)], (0, 100)),
    ([fact(FINITE, 100), fact(INDEFINITE, 5, "us-gaap:TrademarksMember")], (0, None)),  # that total is not given
    ([fact(FINITE, 50), fact(FINITE, 60, "us-gaap:PatentsMember")], (0, None)),  # more than their total
    ([fact(TOTAL, 100), fact(TOTAL, 90, unit="EUR")], (0, None)),
    ([fact("us-gaap:DeferredTaxLiabilitiesGoodwillAndIntangibleAssetsIntangibleAssets", 5)], (0, 0)),
])
def test_what_the_note_does_not_settle_stays_a_range(facts, found):
    assert rights(*facts) == found


@pytest.mark.parametrize("member, kind", [
    ("us-gaap:DevelopedTechnologyRightsMember", "rights"), ("us-gaap:LicensingAgreementsMember", "rights"),
    ("us-gaap:CustomerContractsMember", "not_rights"), ("us-gaap:InProcessResearchAndDevelopmentMember", "in_doubt"),
    ("x:SoftwareAndRelatedRelationshipsMember", "in_doubt"), ("us-gaap:MarketingRelatedIntangibleAssetsMember", "in_doubt"),
])
def test_kinds_are_told_apart_by_their_words(member, kind):
    assert kind_of(member) == kind


def screen(profile="owner_lenient", ranges=None, rights=(0, 0), **changes):
    stub = Stub(ranges or {}, **changes)
    stub.named_rights = lambda ticker, financials: FigureRange(D(rights[0]), None if rights[1] is None else D(rights[1]), "rights")
    return ScreenEngine(stub, profile=profile).screen("TEST", fail_on_insufficient_data=False)


@pytest.mark.parametrize("found, status", [
    ((200, 200), "compliant"), ((200, None), "compliant"), ((199, 199), "non_compliant"),
    ((0, 199), "non_compliant"), ((0, 200), "insufficient_data"), ((0, None), "insufficient_data"),
])
def test_named_rights_are_added_to_physical_assets(found, status):
    assert screen(tangible_assets=100, rights=found).status == status
    assert screen("owner_default", tangible_assets=100, rights=found).status == "non_compliant"


def test_each_check_may_pass_under_either_base():
    # Debt passes only against market cap, deposits only against total assets.
    mixed = dict(interest_bearing_debt=400, total_assets=1000, tangible_assets=500, market_cap=2000)
    result = screen(**mixed)
    assert result.status == "compliant" and result.screens["debt"]["method"] == "market_cap_method"
    assert "Failed by" not in result.report
    assert screen("owner_default", **mixed).reason_codes == ["debt_ratio_exceeded"]
    failing = screen(**{**mixed, "market_cap": 1000})
    assert (failing.status, failing.reason_codes) == ("non_compliant", ["debt_ratio_exceeded"])


def test_one_base_is_enough_and_an_unknown_one_never_fails():
    assert screen(market_cap=None).status == "compliant"
    assert screen(market_cap=None, interest_bearing_debt=400).status == "insufficient_data"
