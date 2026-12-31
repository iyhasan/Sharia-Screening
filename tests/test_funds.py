import json
import sys
from decimal import Decimal

import pytest

from fund_reports import holding, one_fund
from sharia_screener import cli
from sharia_screener.exceptions import ConfigurationError, ValidationError
from sharia_screener.funds import screen_fund
from sharia_screener.providers.local_json import LocalJsonProvider
from test_cli import COMPLIANT_PAYLOAD

CLEAN = holding("Clean Co", "60", cusip="111111111")
BANK = holding("Bank Co", "30", cusip="222222222")
TICKERS = {"CLEAN": "1", "BANK": "2"}
FAILS = [("20261201", "111111111", "CLEAN"), ("20261201", "222222222", "BANK")]
BANK_DATA = {"profile": {"name": "Bank Co", "sector": "Financial", "industry": "Commercial Bank"}, "financials": {}}


@pytest.fixture(autouse=True)
def own_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("SHARIA_SCREENER_CACHE", str(tmp_path))


def _provider(*held, **options):
    provider = LocalJsonProvider({"companies": {**COMPLIANT_PAYLOAD["companies"], "BANK": BANK_DATA}})
    provider.sec = one_fund(*held, tickers=TICKERS, fails_rows=FAILS, **options)
    return provider


def test_weights_by_ruling_add_up_to_the_whole_fund():
    fund = screen_fund("FUND", _provider(
        BANK, CLEAN, holding("Odd Co", "5"), holding("Cash Fund", "4", asset="STIV", issuer="RF")))

    assert fund.stocks == {"compliant": 60, "non_compliant": 30, "unknown": 5}
    assert fund.other_holdings == {"cash_fund": 4}
    assert (fund.holdings_weight, fund.not_in_holdings, fund.cash) == (99, 1, Decimal("1.5"))
    assert [h.status for h in fund.holdings] == ["compliant", "non_compliant", "unknown", ""]
    assert fund.rulings["BANK"].reason_codes == ["prohibited_activity"]
    assert fund.fully_compliant is False


def test_fully_compliant_needs_every_holding_to_be_a_stock_that_passed():
    assert screen_fund("FUND", _provider(CLEAN)).fully_compliant is True
    lent = holding("Clean Co", "60", cusip="111111111", loan='<loanByFundCondition isLoanByFund="Y" loanVal="2"/>')
    for held, options in [([CLEAN, holding("Odd Co", "0")], {}), ([CLEAN, holding("T-Bill", "1", asset="DBT")], {}),
                          ([lent], {}), ([CLEAN], {"borrowed": "3"}), ([CLEAN], {"borrowed": "N/A"}), ([], {})]:
        fund = screen_fund("FUND", _provider(*held, **options))
        assert fund.fully_compliant is None and fund.not_shown_compliant
    assert screen_fund("FUND", _provider(lent)).on_loan == 2


def test_a_limit_screens_the_largest_and_counts_the_rest():
    fund = screen_fund("FUND", _provider(BANK, CLEAN), max_stocks=1)

    assert list(fund.rulings) == ["CLEAN"] and fund.stocks_not_screened == 1
    assert fund.stocks["unknown"] == 30 and "not screened" in fund.holdings[1].reason
    with pytest.raises(ValidationError):
        screen_fund("FUND", _provider(), max_stocks=-1)


@pytest.mark.parametrize("known", [{"BANK": "non_compliant"}, {"BANK": "non_compliant"}.get])
def test_known_rulings_are_used_and_not_counted(known):
    fund = screen_fund("FUND", _provider(BANK, CLEAN), max_stocks=0, known=known)
    assert fund.stocks == {"compliant": 0, "non_compliant": 30, "unknown": 60} and not fund.rulings


def test_a_known_ruling_must_be_a_status():
    with pytest.raises(ValidationError, match="halal"):
        screen_fund("FUND", _provider(CLEAN), known={"CLEAN": "halal"})


def test_holdings_that_are_not_plainly_owned_shares_stay_unknown():
    fund = screen_fund("FUND", _provider(
        holding("Clean Co", "9", pct="3", cusip="111111111"),
        holding("Clean Co", "8", cusip="111111111", title="CLEAN CO - CVR (APRIL 2026)"),
        holding("Clean Co", "7", cusip="111111111", payoff="N/A")))

    assert fund.stocks["unknown"] == 24 and not fund.rulings
    assert ["disagree" in fund.holdings[0].reason, "right or warrant" in fund.holdings[1].reason] == [True, True]
    assert any("Weights here come from the values" in note for note in fund.notes)


def test_a_swap_is_reported_with_what_it_stands_for():
    def swap(currency):
        return holding("N/A", "2", asset="DE", payoff="N/A", title="Total Return Swap", extra=(
            "<derivativeInfo><swapDeriv><notionalAmt>250</notionalAmt>"
            f"<curCd>{currency}</curCd></swapDeriv></derivativeInfo>"))

    fund = screen_fund("FUND", _provider(swap("USD")))
    assert fund.other_holdings == {"derivative": 2} and fund.derivative_notional == 250
    assert fund.holdings[0].name == "Total Return Swap"
    assert screen_fund("FUND", _provider(swap("EUR"))).derivative_notional is None


def test_a_provider_without_the_sec_is_refused():
    with pytest.raises(ConfigurationError, match="unified"):
        screen_fund("FUND", LocalJsonProvider({"companies": {}}))


def test_cli_prints_the_fund(monkeypatch, capsys):
    monkeypatch.setattr(cli, "UnifiedProvider", lambda **options: _provider(BANK, CLEAN))
    monkeypatch.setattr(sys, "argv", "sharia-screener --provider unified --fund FUND --max-stocks 1".split())
    cli.main()
    fund = json.loads(capsys.readouterr().out)["fund"]

    assert Decimal(fund["stocks"]["compliant"]) == 60 and fund["report_date"] == "2026-09-30"
    assert fund["holdings"][0]["ticker"] == "CLEAN" and "rulings" not in fund
