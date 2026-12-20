"""Interest-bearing securities beside cash: balance-sheet lines only, at the one balance-sheet date."""
from decimal import Decimal

import pytest

from sharia_screener.datasources.balance_sheet import interest_bearing_securities


def securities(cash=None, **tags):
    values = {t: Decimal(v) for t, v in tags.items()}
    return interest_bearing_securities(values.get, lambda t: t in values, None if cash is None else Decimal(cash))


def test_current_and_noncurrent_lines_are_added():
    # AAPL 2026-09-26 in $m.
    value, notes, problem = securities(36305, MarketableSecuritiesCurrent=20417, MarketableSecuritiesNoncurrent=80213)
    assert (value, problem) == (100630, None)
    assert "interest-bearing securities, non-current: MarketableSecuritiesNoncurrent 80213" in notes


def test_the_cash_and_short_term_investments_subtotal_gives_the_current_part():
    value, notes, _ = securities(4359, CashCashEquivalentsAndShortTermInvestments=5639, ShortTermInvestments=1280)
    assert value == 1280
    assert notes[0].startswith("interest-bearing securities, current: CashCashEquivalentsAndShortTermInvestments")


def test_a_note_level_total_is_read_only_when_no_line_is_tagged_and_is_flagged():
    # The AFS total can also hold securities counted in cash equivalents.
    assert securities(100, MarketableSecuritiesCurrent=50, AvailableForSaleSecuritiesDebtSecuritiesCurrent=70)[0] == 50
    value, notes, _ = securities(100, AvailableForSaleSecuritiesDebtSecuritiesCurrent=70)
    assert value == 70 and any("is a note figure" in n for n in notes)


def test_time_deposits_inside_short_term_investments_are_not_added_again():
    assert securities(100, ShortTermInvestments=600, TimeDepositsAtCarryingValue=600)[0] == 600


def test_no_investment_tag_counts_as_none_with_a_note():
    value, notes, _ = securities(100)
    assert value == 0
    assert "interest-bearing securities, current: none reported, counted as none" in notes


@pytest.mark.parametrize("tags, problem", [
    ({"LongTermInvestments": 37808}, "may hold debt securities"),  # MSFT: equity and debt mixed
    ({"ShortTermInvestments": 11216, "OtherShortTermInvestments": 10660}, "do not add up to one figure"),
    ({"CashCashEquivalentsAndShortTermInvestments": 13957, "ShortTermInvestments": 8067},
     "does not hold the current investment tags"),
])
def test_unclear_investment_lines_are_unknown(tags, problem):
    value, _, reason = securities(7778, **tags)
    assert value is None and problem in reason


def test_conflicting_figures_at_the_date_are_unknown():
    value, _, reason = interest_bearing_securities(lambda t: None, lambda t: t == "ShortTermInvestments", Decimal(1))
    assert value is None and "conflicting" in reason
