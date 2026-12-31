import json
import sys

import pytest

from sharia_screener.cli import main

COMPLIANT_PAYLOAD = {
    "companies": {
        "CLEAN": {
            "profile": {"name": "Clean Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
            "financials": {
                "market_cap": 1000,
                "interest_bearing_debt": 100,
                "interest_bearing_deposits": 100, "interest_bearing_securities": 0, "finance_leases": 0,
                "total_income": 1000,
                "non_permissible_income": 10,
                "total_assets": 1000,
                "tangible_assets": 500,
                "outstanding_shares": 100,
                "as_of": "2025-12-31",
                "balance_sheet_date": "2025-12-31", "market_cap_date": "2025-12-31",
            },
        }
    }
}


def run_cli(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["sharia-screener", *args])
    main()
    return json.loads(capsys.readouterr().out)["results"]


def test_cli_prints_ratio_screen_results_as_json(monkeypatch, capsys):
    results = run_cli(monkeypatch, capsys, "--ticker", "AAPL", "--provider", "local", "--data", "data/example.json")

    assert results[0]["status"] == "non_compliant"
    book = results[0]["methodologies"]["total_assets_method"]
    assert book["ratios"]["debt_to_total_assets"] == "0.3125"


def test_cli_prints_decimals_as_exact_strings(monkeypatch, capsys):
    results = run_cli(
        monkeypatch,
        capsys,
        "--ticker", "CLEAN",
        "--provider", "local",
        "--json", json.dumps(COMPLIANT_PAYLOAD),
        "--holdings", '{"CLEAN": 3}',
    )

    result = results[0]
    assert result["status"] == "compliant"
    assert result["ratios"]["debt_to_market_cap"] == "0.1000"
    assert result["wash_percentage"] == "1.00"
    assert result["wash_amount_per_share"] == "0.1000"
    assert result["investor_wash_amount"] == "0.3000"
    assert result["methodologies"]["market_cap_method"]["ratios"]["non_permissible_income_pct"] == "1.00"


def test_cli_prints_every_ticker_and_exits_3_when_one_lacks_data(monkeypatch, capsys):
    payload = json.dumps(COMPLIANT_PAYLOAD)
    monkeypatch.setattr(
        sys, "argv", ["sharia-screener", "--tickers", "MISSING,CLEAN", "--provider", "local", "--json", payload]
    )

    with pytest.raises(SystemExit) as excinfo:
        main()

    assert excinfo.value.code == 3
    results = json.loads(capsys.readouterr().out)["results"]
    assert [(r["ticker"], r["status"]) for r in results] == [
        ("MISSING", "insufficient_data"),
        ("CLEAN", "compliant"),
    ]
    assert results[0]["compliant"] is False
    assert results[0]["reason_codes"] == ["data_source_error"]
    assert results[0]["missing_inputs"] == []


def test_cli_setup_error_stops_the_run_with_a_message(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["sharia-screener", "--ticker", "CLEAN", "--provider", "local"])

    with pytest.raises(SystemExit, match="--data is required"):
        main()
    assert capsys.readouterr().out == ""
