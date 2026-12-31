"""Foreign filers end to end, from recorded filings (tests/fixtures/foreign/)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

import recorded_foreign
from sharia_screener import screen_ticker
from sharia_screener.datasources.cover_page import Listing
from sharia_screener.datasources.foreign_filings import _with_whole_debt_only
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.providers.unified_provider import UnifiedProvider


@pytest.fixture
def served(monkeypatch):
    def serve(ticker):
        return recorded_foreign.patch_network(monkeypatch, ticker), UnifiedProvider("Test test@example.com")

    return serve


def market_cap(ticker, provider):
    figures = SimpleNamespace(balance_sheet_date=date(2026, 3, 31))
    return provider.foreign.market_cap(ticker, "statement_date", figures, date(2026, 12, 30))


def screen(ticker, provider):
    return screen_ticker(ticker, provider, fail_on_insufficient_data=False)


def test_cenovus_is_read_from_its_40f_income_and_6k_balance_sheet(served):
    _, provider = served("CVE")
    figures = provider.get_financials("CVE")
    rate = figures.statement_currency["per_usd"]

    assert figures.as_of == "balance sheet 2026-09-30; income FY 2025-01-01 to 2025-12-31"
    assert figures.statement_currency["currency"] == "CAD" and str(figures.statement_currency["rate_date"]) == "2026-09-30"
    # Long-term debt and revenue in the filings, in millions of Canadian dollars.
    assert round(figures.interest_bearing_debt * rate / 10**6) == 8547
    assert round(figures.total_income * rate / 10**6) == 49696
    assert round(figures.non_permissible_income * rate / 10**6) == 141


def test_cenovus_total_assets_ratios_are_those_of_the_canadian_dollar_figures(served):
    result = screen("CVE", served("CVE")[1])
    ratios = result.methodologies["total_assets_method"]["ratios"]
    assert result.status == "compliant"
    assert ratios["debt_to_total_assets"] == Decimal("0.1256")
    assert result.market_cap_basis["statement_currency"]["per_usd"] == Decimal("1.4191299676895142")


def test_no_exchange_rate_leaves_the_market_cap_method_unknown(served):
    yahoo, provider = served("CVE")
    del yahoo["histories"]["CAD=X"]
    result = screen("CVE", provider)
    assert result.status == "insufficient_data"
    assert result.methodologies["total_assets_method"]["status"] == "compliant"
    assert result.methodologies["market_cap_method"]["status"] == "insufficient_data"
    assert result.market_cap_basis["value"] is None and "no CAD=X close" in result.market_cap_basis["unknown_reason"]
    assert result.wash_amount_per_share is None


def test_bhp_lease_liabilities_are_split_from_its_interest_bearing_liabilities(served):
    figures = served("BHP")[1].get_financials("BHP")
    assert figures.interest_bearing_debt == Decimal("23625000000")
    assert figures.debt_components["finance_leases"] == Decimal("3496000000")
    # Its other financial assets are not split between deposits and equity stakes.
    assert figures.deposit_components["interest_bearing_securities"] is None
    assert "OtherNoncurrentFinancialAssets" in figures.unknown_reasons["interest_bearing_securities"]


def test_bhp_market_cap_is_half_its_ordinary_shares_at_the_receipts_price(served):
    result = screen("BHP", served("BHP")[1])
    shares = result.market_cap_basis["shares"]
    assert shares["ordinary_shares_per_listed_share"] == Decimal("2")
    assert shares["shares"] == Decimal("5081391706") / 2


def test_a_ratio_that_yahoos_count_contradicts_gives_no_market_cap(served):
    yahoo, provider = served("BHP")
    yahoo["info"]["impliedSharesOutstanding"] *= 2
    result = screen("BHP", provider)
    assert result.market_cap_basis["value"] is None and "more than 10% apart" in result.market_cap_basis["unknown_reason"]


def test_a_receipt_with_no_filed_ratio_gives_no_market_cap(served, monkeypatch):
    _, provider = served("BABA")
    load = SecFilingSource._load

    def without_ratio(self, *args):
        filing = load(self, *args)
        object.__setattr__(filing, "listings", (Listing("BABA", "American Depositary Shares", None),))
        return filing

    monkeypatch.setattr(SecFilingSource, "_load", without_ratio)
    assert "does not say of how many shares" in market_cap("BABA", provider)["unknown_reason"]


def test_honda_is_read_under_ifrs_only_though_old_us_gaap_figures_remain(served):
    provider = served("HMC")[1]
    assert "Assets" in provider.sec.get_company_facts("HMC")["facts"]["us-gaap"]
    figures = provider.get_financials("HMC")
    rate = figures.statement_currency["per_usd"]
    assert figures.as_of == "balance sheet 2026-03-31; income FY 2025-04-01 to 2026-03-31"
    # Current and non-current financing liabilities, in millions of yen.
    assert round(figures.interest_bearing_debt * rate / 10**6) == 5004712 + 8475151
    # Property is given only as leased out and not leased out; the two complete the asset total.
    assert round(figures.tangible_assets * rate / 10**6) == 2531166 + 6433793 + 3196382


def test_alibaba_uses_the_yuan_figures_and_its_balance_sheet_count(served):
    provider = served("BABA")[1]
    assert provider.foreign.statements("BABA", provider.sec.get_financials("BABA"))["statement_currency"] == "CNY"
    # The 20-F cover count, 1,858,037,427, lost its last digit; the balance sheet has 18,580,374,278.
    assert market_cap("BABA", provider)["shares"]["shares"] == Decimal("18580374278") / 8


def test_debt_partly_under_the_filers_own_tags_is_unknown(served):
    """Alibaba's balance sheet has 193,159 million yuan of bank borrowings and senior notes that companyfacts lacks."""
    provider = served("BABA")[1]
    companyfacts = provider.sec.get_financials("BABA")
    assert companyfacts["interest_bearing_debt"] == Decimal("55861000000")
    figures = provider.foreign.statements("BABA", companyfacts)
    assert figures["interest_bearing_debt"] is None
    assert "ConvertibleDebtNoncurrent 55861000000" in figures["debt_problem"]
    assert "interest_bearing_debt" in screen("BABA", provider).missing_inputs


def test_debt_is_known_when_a_tag_totals_the_long_term_debt():
    def debt(*tags):
        figures = {"interest_bearing_debt": Decimal(1), "debt_components": [(t, Decimal(1)) for t in tags]}
        return _with_whole_debt_only(figures)["interest_bearing_debt"]

    assert debt("LongTermDebtNoncurrent", "ShortTermBorrowings") == 1
    assert debt("LongTermDebt - LongTermDebtCurrent", "LongTermDebtCurrent") == 1
    assert debt("LongTermDebtCurrent", "OtherLongTermDebtNoncurrent") is None
    assert debt("FinanceLeaseLiability - FinanceLeaseLiabilityCurrent") is None
