from datetime import date
from decimal import Decimal

import pytest

from sharia_screener.datasources.fed_rates import FedRates
from sharia_screener.exceptions import UpstreamDataError


def _page(direction, *rows):
    cells = "".join(f"<tr><th>{d}</th><td>{r}</td></tr>" for d, r in rows)
    return f"<p>Historical Rates (Rates in {direction})</p><table><tr><th>Date</th><th>Rate</th></tr>{cells}</table>"


def test_rates_quoted_per_dollar_are_kept_and_no_data_days_left_out():
    rates = FedRates(lambda url: _page("yen per U.S. dollar", ("29-SEP-26", "150.10"), ("30-SEP-26", "ND"), ("1-OCT-26", "151.00")))
    assert rates.per_usd("JPY") == {date(2026, 9, 29): Decimal("150.10"), date(2026, 10, 1): Decimal("151.00")}


def test_rates_quoted_in_dollars_are_turned_round():
    rates = FedRates(lambda url: _page("U.S. dollars per EU euro", ("30-SEP-26", "1.2500")))
    assert rates.per_usd("EUR") == {date(2026, 9, 30): Decimal("0.8")}


def test_an_unstated_direction_is_an_error_not_a_guess():
    with pytest.raises(UpstreamDataError):
        FedRates(lambda url: _page("something else", ("30-SEP-26", "1.25"))).per_usd("EUR")


def test_a_currency_the_release_does_not_carry_is_empty():
    assert FedRates(lambda url: pytest.fail("asked")).per_usd("COP") == {}
