"""UnifiedProvider and ScreenEngine on the recorded SEC and Yahoo payloads (see tests/fixtures/README.md)."""
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener.exceptions import UpstreamDataError

M = Decimal("1000000")


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


@pytest.mark.parametrize("ticker", ["AAPL", "MSFT"])
def test_no_interest_income_tag_leaves_non_permissible_income_missing(unified, ticker):
    with pytest.raises(UpstreamDataError, match=rf"data for {ticker}: non_permissible_income$"):
        unified.get_financials(ticker)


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


def test_ghc_shares_fall_back_to_yahoo_with_a_note(unified):
    fin = unified.get_financials("GHC")
    assert fin.outstanding_shares == Decimal("3204785")
    assert "shares_outstanding taken from Yahoo Finance (no SEC figure); its period may differ from as_of" \
        in fin.estimation_notes
    assert fin.non_permissible_income == Decimal("8257000")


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
