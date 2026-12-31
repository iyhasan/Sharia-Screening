"""UnifiedProvider and ScreenEngine on the recorded SEC and Yahoo payloads (see tests/fixtures/README.md)."""
from dataclasses import replace
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener.datasources.sec_filing_source import COVER_SHARES, SecFilingSource
from sharia_screener.providers import unified_provider
from sharia_screener.exceptions import UpstreamDataError

M = Decimal("1000000")
# No price history is recorded for these tickers.
TODAYS_CAP = {"market_cap_date": "provider_current"}


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


@pytest.mark.parametrize("ticker", ["AAPL", "MSFT"])
def test_no_interest_income_tag_leaves_non_permissible_income_unknown(unified, ticker):
    fin = unified.get_financials(ticker)
    assert fin.non_permissible_income is None
    assert "reports no interest income" in fin.unknown_reasons["non_permissible_income"]


@pytest.mark.parametrize("ticker, accession", [
    ("AAPL", "0000320193-26-000026"), ("MSFT", "0001193125-26-323660"), ("NVDA", "0001045810-26-000021"),
])
def test_inline_xbrl_segments_are_read_and_none_is_prohibited(unified, ticker, accession):
    notes = unified.get_financials(ticker).estimation_notes
    assert f"segment revenue read from SEC 10-K {accession} " \
        "(srt:ProductOrServiceAxis, us-gaap:StatementBusinessSegmentsAxis); prohibited: none" in notes


def test_brk_b_without_sec_debt_is_unknown_not_filled_from_yahoo(unified):
    fin = unified.get_financials("BRK-B")
    assert fin.interest_bearing_debt is None and fin.tangible_assets is None
    assert fin.missing_required == ["interest_bearing_debt", "tangible_assets"]
    assert fin.total_assets is not None and fin.total_income is not None


def test_brk_b_insurance_segment_is_the_known_part_of_non_permissible_income(unified):
    notes = []
    period_end = unified.sec.get_financials("BRK-B")["income_period_end"]
    assert unified._segment_revenue("BRK-B", period_end, notes)[0] == 104212 * M
    assert "prohibited: us-gaap:StatementBusinessSegmentsAxis: Berkshire Hathaway Insurance Group 104212000000" in (
        " ".join(notes)
    )
    # Insurance bundled with other businesses is not counted as prohibited.
    assert "segment revenue: Insurance And Other, Insurance Corporate And Other: each names a prohibited " \
        "activity together with others, so none of it is counted" in notes


def test_nvda_non_permissible_income_is_interest_with_no_prohibited_segment(unified):
    fin = unified.get_financials("NVDA")
    assert fin.non_permissible_income == 2300 * M
    assert "non_permissible_income includes prohibited SEC segment revenues" not in fin.estimation_notes
    assert fin.non_permissible_income_coverage == "complete"


def test_msft_unknown_interest_income_is_insufficient_data_not_compliant(unified):
    result = ScreenEngine(unified, rulings={**TODAYS_CAP, "unclear_figures": "stay_unknown"}).screen(
        "MSFT", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert {k: s["status"] for k, s in result.screens.items()} == {
        "debt": "pass", "deposits": "unknown", "non_permissible_income": "unknown", "tangible_assets": "pass",
    }
    # Its long-term investments may hold debt securities, so cash plus securities is unknown.
    assert set(result.missing_inputs) == {"non_permissible_income", "interest_bearing_deposits"}

    # Its deposits pass by range, but InvestmentIncomeNet bounds no interest income.
    default = ScreenEngine(unified, rulings=TODAYS_CAP).screen("MSFT", fail_on_insufficient_data=False)
    assert default.status == "insufficient_data"
    assert {k for k, s in default.screens.items() if s["status"] == "unknown"} == {"non_permissible_income"}


def test_aapl_fails_deposits_and_tangible_assets_whatever_its_interest_income(unified):
    result = ScreenEngine(unified).screen("AAPL")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["deposit_ratio_exceeded", "tangible_assets_below_threshold"]
    assert result.screens["non_permissible_income"]["status"] == "unknown"


def test_nvda_financials(unified):
    fin = unified.get_financials("NVDA")
    assert fin.market_cap == Decimal("2966879993856")
    assert fin.interest_bearing_debt == 32371 * M
    assert fin.interest_bearing_deposits == 29089 * M
    assert fin.total_income == 215938 * M
    assert fin.non_permissible_income == 2300 * M
    assert fin.total_assets == 372188 * M
    assert fin.tangible_assets == (19227 + 39724 + 6383) * M
    assert fin.outstanding_shares == Decimal("24000000000")
    assert not [n for n in fin.estimation_notes if "Yahoo" in n]


def test_nvda_fails_tangible_assets_once_receivables_no_longer_count(unified):
    # It passed at 39.33% when receivables counted; real assets alone are 17.55% (bug 6b20bd325d56a6b033f2eb18).
    result = ScreenEngine(unified).screen("NVDA")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["tangible_assets_below_threshold"]
    assert result.ratios["tangible_assets_pct"] == Decimal("17.55")
    assert result.ratios["debt_to_market_cap"] == Decimal("0.0064")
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
    total, detail = unified._share_counts("GOOGL", None, notes)
    assert total == Decimal("12097000000")
    assert notes[0].endswith("summed over 3 classes: goog:CapitalClassCMember 5438000000 + "
                             "us-gaap:CommonClassAMember 5822000000 + us-gaap:CommonClassBMember 837000000")
    # Alphabet's classes have identical economic rights, so normalized is the same count.
    assert (detail.normalized, detail.screened_class, detail.screened_weight) == (
        total, "us-gaap:CommonClassAMember", Decimal("1"))


def test_brk_b_normalized_count_weights_class_a_by_1500(unified):
    notes = []
    total, detail = unified._share_counts("BRK-B", None, notes)
    a, b = Decimal("511820"), Decimal("1389605139")
    assert total == a + b  # equal weight: every share once
    assert {c.member: (c.shares, c.weight) for c in detail.classes} == {
        "us-gaap:CommonClassAMember": (a, Decimal("1500")),
        "us-gaap:CommonClassBMember": (b, Decimal("1")),
    }
    assert detail.normalized == a * 1500 + b  # in Class B shares
    assert (detail.screened_class, detail.screened_weight) == ("us-gaap:CommonClassBMember", Decimal("1"))
    assert detail.problem is None


def test_a_dual_class_issuer_without_weights_on_file_has_no_normalized_count(unified, monkeypatch):
    monkeypatch.setattr(unified_provider, "issuer_classes", lambda cik: None)
    notes = []
    total, detail = unified._share_counts("GHC", None, notes)
    assert total == Decimal("4361835")
    assert detail.normalized is None
    assert detail.problem == ("no economic weight on file for us-gaap:CommonClassAMember, "
                              "us-gaap:CommonClassBMember (sharia_screener/data/share_classes.json)")


def test_a_single_class_filer_keeps_the_companyfacts_count_and_normalizes_to_it(unified):
    fin = unified.get_financials("NVDA")
    assert fin.share_classes.normalized == fin.outstanding_shares == Decimal("24000000000")
    assert fin.share_classes.screened_weight == 1 and fin.share_classes.problem is None


def test_a_companyfacts_count_beside_per_class_cover_counts_is_not_used(unified, monkeypatch):
    # companyfacts keeps only the undimensioned fact: a filer that tags Class A without a
    # dimension and Class B with one would hand it Class A alone.
    load = SecFilingSource.latest_annual_filing

    def class_a_undimensioned(self, ticker):
        filing = load(self, ticker)
        facts = [replace(f, dimensions=()) if f.concept == COVER_SHARES and "ClassA" in str(f.dimensions) else f
                 for f in filing.facts]
        return replace(filing, facts=tuple(facts))

    monkeypatch.setattr(SecFilingSource, "latest_annual_filing", class_a_undimensioned)
    notes = []
    total, detail = unified._share_counts("GHC", Decimal("964001"), notes)
    assert total is None and detail.normalized is None
    assert notes == ["shares_outstanding: no complete share count in SEC 10-K 0001628280-26-011405 (the "
                     "undimensioned cover-page count 964001 is not the sum of the per-class counts 3397834)"]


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
    # Real assets only (docs/ESTIMATES.md): PP&E + inventory + operating-lease ROU.
    result = ScreenEngine(unified, rulings=TODAYS_CAP).screen("GHC")
    assert result.status == "non_compliant"
    assert result.reason_codes == ["tangible_assets_below_threshold"]
    assert result.ratios["tangible_assets_pct"] == Decimal("16.08")


@pytest.mark.parametrize("ticker, industry", [
    ("AAPL", "Electronic Computers; Consumer Electronics"),
    ("GHC", "Services-Educational Services; Conglomerates"),
])
def test_profile_joins_sec_and_yahoo_industries(unified, ticker, industry):
    assert unified.get_company_profile(ticker).industry == industry
