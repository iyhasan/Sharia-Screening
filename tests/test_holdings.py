"""Holdings are checked where they enter: screen_ticker / ScreenEngine.screen, screen_many and the CLI."""
import json
import sys
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.api import screen_many, screen_ticker
from sharia_screener.cli import main
from sharia_screener.exceptions import ValidationError
from sharia_screener.providers.local_json import LocalJsonProvider
from test_cli import COMPLIANT_PAYLOAD

PROVIDER = LocalJsonProvider(COMPLIANT_PAYLOAD)  # CLEAN: 100 shares, wash 0.1000 per share


def test_holdings_keys_match_whatever_their_case():
    results = screen_many(["clean"], PROVIDER, holdings={"clean": Decimal("5")})
    assert results[0].investor_wash_amount == Decimal("0.5000")


def test_holdings_keys_that_collide_once_upper_cased_are_refused():
    with pytest.raises(ValidationError, match="CLEAN more than once"):
        screen_many(["CLEAN"], PROVIDER, holdings={"clean": Decimal("5"), "CLEAN": Decimal("7")})


@pytest.mark.parametrize("shares, message", [
    (Decimal("-5"), "negative"),
    (Decimal("NaN"), "not finite"),
    (Decimal("Infinity"), "not finite"),
    (float("nan"), "not finite"),
    ("ten", "not a number"),
    (True, "not a number"),
])
def test_bad_share_counts_are_refused(shares, message):
    with pytest.raises(ValidationError, match=message):
        screen_ticker("CLEAN", PROVIDER, shares_held=shares)
    with pytest.raises(ValidationError, match=message):
        screen_many(["CLEAN"], PROVIDER, holdings={"CLEAN": shares})


def test_a_bad_holding_stops_the_batch_even_when_data_gaps_do_not():
    # Bad caller input is not a data gap: fail_on_insufficient_data=False does not soften it.
    with pytest.raises(ValidationError):
        screen_many(["CLEAN"], PROVIDER, holdings={"CLEAN": Decimal("-1")}, fail_on_insufficient_data=False)


def test_zero_and_whole_outstanding_shares_are_accepted():
    engine = ScreenEngine(PROVIDER)
    assert engine.screen("CLEAN", shares_held=Decimal("0")).investor_wash_amount == Decimal("0")
    assert engine.screen("CLEAN", shares_held=100).investor_wash_amount == Decimal("10.0000")


def test_more_shares_than_outstanding_is_refused():
    with pytest.raises(ValidationError, match=r"\(101\) exceeds its outstanding shares \(100\)"):
        ScreenEngine(PROVIDER).screen("CLEAN", shares_held=Decimal("101"), fail_on_insufficient_data=False)


def run_cli(monkeypatch, holdings):
    argv = ["sharia-screener", "--ticker", "clean", "--provider", "local",
            "--json", json.dumps(COMPLIANT_PAYLOAD), "--holdings", holdings]
    monkeypatch.setattr(sys, "argv", argv)
    main()


def test_cli_matches_a_mixed_case_fractional_holding(monkeypatch, capsys):
    run_cli(monkeypatch, '{"Clean": 2.123456789012345678}')
    result = json.loads(capsys.readouterr().out)["results"][0]
    # Exact 0.21234...; an amount owed rounds up, never down.
    assert result["investor_wash_amount"] == "0.2124"


@pytest.mark.parametrize("holdings, message", [
    ('{"CLEAN": -3}', "negative"),
    ('{"CLEAN": NaN}', "not finite"),
    ('{"clean": 1, "CLEAN": 2}', "more than once"),
    ('{"CLEAN": "x"}', "not a number"),
    ('[3]', "JSON object"),
])
def test_cli_refuses_bad_holdings(monkeypatch, holdings, message):
    with pytest.raises(SystemExit, match=message):
        run_cli(monkeypatch, holdings)
