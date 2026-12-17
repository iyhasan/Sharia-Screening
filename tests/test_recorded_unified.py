"""UnifiedProvider and ScreenEngine on the recorded SEC and Yahoo payloads (see tests/fixtures/README.md)."""
from dataclasses import replace
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.exceptions import UpstreamDataError

M = Decimal("1000000")


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


@pytest.mark.parametrize("ticker", ["AAPL", "MSFT"])
def test_no_interest_income_tag_leaves_non_permissible_income_unknown(unified, ticker):
    fin = unified.get_financials(ticker)
    assert fin.non_permissible_income is None
    assert "reports no interest income" in fin.unknown_reasons["non_permissible_income"]


def test_msft_unknown_interest_income_is_insufficient_data_not_compliant(unified):
    result = ScreenEngine(unified).screen("MSFT", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert {k: s["status"] for k, s in result.screens.items()} == {
        "debt": "pass", "deposits": "pass", "non_permissible_income": "unknown", "tangible_assets": "pass",
    }
    assert result.missing_inputs == ["non_permissible_income"]


def test_aapl_fails_tangible_assets_whatever_its_interest_income(unified):
    result = ScreenEngine(unified).screen("AAPL")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["tangible_assets_below_threshold"]
    assert result.screens["non_permissible_income"]["status"] == "unknown"


def test_nvda_financials(unified):
    fin = unified.get_financials("NVDA")
    assert fin.market_cap == Decimal("2966879993856")
    assert fin.interest_bearing_debt == 32371 * M
    assert fin.interest_bearing_deposits == 29089 * M
    assert fin.total_income == 215938 * M
    assert fin.non_permissible_income == 2300 * M
    assert fin.total_assets == 372188 * M
    assert fin.tangible_assets == 146367 * M
    assert fin.outstanding_shares == Decimal("24000000000")
    assert not [n for n in fin.estimation_notes if "Yahoo" in n]


def test_nvda_screens_compliant(unified):
    result = ScreenEngine(unified).screen("NVDA")
    assert result.status == "compliant"
    assert result.ratios["debt_to_market_cap"] == Decimal("0.0109")
    assert result.ratios["non_permissible_income_pct"] == Decimal("1.07")


def test_ghc_shares_are_the_filed_per_class_sum(unified):
    fin = unified.get_financials("GHC")
    assert fin.outstanding_shares == Decimal("4361835")
    assert (
        "shares_outstanding from SEC 10-K 0001628280-26-011405 cover page "
        "(dei:EntityCommonStockSharesOutstanding as of 2026-02-20), summed over 2 classes: "
        "us-gaap:CommonClassAMember 964001 + us-gaap:CommonClassBMember 3397834"
    ) in fin.estimation_notes
    assert not [n for n in fin.estimation_notes if "Yahoo" in n]
    assert fin.non_permissible_income == Decimal("8257000")


def test_googl_shares_count_all_three_classes(unified):
    # get_financials stops on GOOGL's missing non_permissible_income, so ask for the share step itself.
    notes = []
    assert unified._filed_share_count("GOOGL", notes) == Decimal("12097000000")
    assert notes[0].endswith("summed over 3 classes: goog:CapitalClassCMember 5438000000 + "
                             "us-gaap:CommonClassAMember 5822000000 + us-gaap:CommonClassBMember 837000000")


def test_ghc_shares_fall_back_to_yahoo_when_a_class_is_missing(unified, monkeypatch):
    load = SecFilingSource.latest_annual_filing

    def without_class_b(self, ticker):
        filing = load(self, ticker)
        facts = [f for f in filing.facts if not (
            f.concept == "dei:EntityCommonStockSharesOutstanding" and "ClassB" in str(f.dimensions))]
        return replace(filing, facts=tuple(facts))

    monkeypatch.setattr(SecFilingSource, "latest_annual_filing", without_class_b)
    fin = unified.get_financials("GHC")
    assert fin.outstanding_shares == Decimal("4168786")
    assert fin.estimation_notes[:2] == [
        "shares_outstanding: no complete share count in SEC 10-K 0001628280-26-011405 "
        "(no cover-page count for us-gaap:CommonClassBMember)",
        "shares_outstanding taken from Yahoo Finance (no SEC figure); its period may differ from as_of",
    ]


def test_an_unreadable_filing_falls_back_to_yahoo_with_a_note(unified, monkeypatch):
    def unreadable(self, ticker):
        raise UpstreamDataError("SEC request failed: x")

    monkeypatch.setattr(SecFilingSource, "latest_annual_filing", unreadable)
    fin = unified.get_financials("GHC")
    assert fin.outstanding_shares == Decimal("4168786")
    assert "shares_outstanding: SEC annual filing could not be read (SEC request failed: x)" in fin.estimation_notes


def test_ghc_fails_the_tangible_asset_screen(unified):
    # Tangible assets are estimated as PP&E + inventory + receivables + lease assets (docs/ESTIMATES.md).
    result = ScreenEngine(unified).screen("GHC")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["tangible_assets_below_threshold"]
    assert result.ratios["tangible_assets_pct"] == Decimal("17.74")


@pytest.mark.parametrize("ticker, industry", [
    ("AAPL", "Electronic Computers; Consumer Electronics"),
    ("GHC", "Services-Educational Services; Conglomerates"),
])
def test_profile_joins_sec_and_yahoo_industries(unified, ticker, industry):
    assert unified.get_company_profile(ticker).industry == industry
