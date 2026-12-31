from datetime import date
from decimal import Decimal

import pytest

from fund_reports import FakeSec, holding, one_fund, report
from sharia_screener.datasources.fund_holdings import FundHoldings
from sharia_screener.exceptions import UpstreamDataError


def _kind(**given):
    return FundHoldings(one_fund(holding("X", "1", **given))).latest("FUND").holdings[0].kind


def test_reads_the_funds_own_series():
    fund = FundHoldings(one_fund(holding("3M Co", "2.5", cusip="88579Y101", isin="US88579Y1010"))).latest("fund")

    assert (fund.name, fund.series_id, fund.cik) == ("Test Fund", "S1", "36405")
    # repPdEnd is the end of the fiscal year, not the day the holdings are for.
    assert (fund.report_date, fund.filed) == (date(2026, 9, 30), date(2026, 11, 27))
    assert fund.holdings[0].cusip == "88579Y101" and fund.holdings[0].weight == Decimal("2.5")
    assert fund.cash == Decimal("1.5") and fund.borrowed == 0


def test_another_series_report_is_refused():
    with pytest.raises(UpstreamDataError, match="another fund's"):
        FundHoldings(one_fund(series="S2")).latest("FUND")


def test_a_unit_trust_is_found_by_its_cik():
    filings = {"0000884394": [("NPORT-P", "2026-11-25", "1")]}
    trust = FakeSec({}, filings, {"1": report(series="", cik="0000884394")}, {"SPY": "0000884394"})
    assert FundHoldings(trust).latest("SPY").name == "Trust"

    # A registrant with several funds: its own ticker does not say which one this is.
    several = FakeSec({}, filings, {"1": report(series="S1", cik="0000884394")}, {"SPY": "0000884394"})
    with pytest.raises(UpstreamDataError, match="another fund's"):
        FundHoldings(several).latest("SPY")


def test_no_form_n_port_means_unknown():
    with pytest.raises(UpstreamDataError, match="holdings are unknown"):
        FundHoldings(FakeSec({}, {}, {}, {"GLD": "0001222333"})).latest("GLD")
    with pytest.raises(UpstreamDataError, match="neither"):
        FundHoldings(FakeSec({}, {}, {})).latest("NOPE")


@pytest.mark.parametrize("amended_day, expected", [("2026-06-30", "2"), ("2026-09-30", "1")])
def test_an_amendment_counts_only_for_the_latest_period(amended_day, expected):
    sec = FakeSec({"FUND": "S1"}, {"S1": [("NPORT-P/A", "2026-12-10", "1"), ("NPORT-P", "2026-11-27", "2")]},
                  {"1": report(day=amended_day), "2": report()})
    assert FundHoldings(sec).latest("FUND").url.endswith(f"/{expected}/primary_doc.xml")


def test_kinds():
    assert _kind() == "stock"
    assert _kind(issuer='<issuerConditional desc="REIT" issuerCat="OTHER"/>') == "stock"
    assert _kind(asset="EP") == "preferred_stock"
    assert _kind(asset="DBT", issuer="UST") == _kind(asset="ABS-MBS", issuer="USGSE") == "debt"
    assert _kind(asset="STIV", issuer="RF") == "cash_fund"
    assert _kind(asset="STIV", issuer="UST") == "short_term_investment"
    assert _kind(asset='<assetConditional assetCat="OTHER" desc="Exchange traded fund"/>', issuer="RF") == "fund"
    assert _kind(asset="RA") == "repurchase_agreement"
    assert _kind(asset="DE", payoff="N/A") == "derivative"
    assert _kind(payoff="Short") == "short_position"
    assert _kind(asset="NEW") == "other"


def test_a_report_without_net_assets_is_refused():
    with pytest.raises(UpstreamDataError, match="net assets"):
        FundHoldings(one_fund(net="N/A")).latest("FUND")
