"""Selectable rulings: profiles, per-decision overrides, custom thresholds and the stamp."""
import json
import sys
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine, screen_many, screen_ticker
from sharia_screener.cli import main
from sharia_screener.exceptions import ConfigurationError
from sharia_screener.models import CompanyProfile, Financials
from sharia_screener.providers.base import DataProvider
from stubs import StatementDatedCap
from sharia_screener.rulings import load_rulebook, resolve

TODAY = date(2026, 12, 18)
CLEAN = {
    "market_cap": Decimal("1000"),
    "interest_bearing_debt": Decimal("100"),
    "interest_bearing_deposits": Decimal("100"),
    "total_income": Decimal("1000"),
    "non_permissible_income": Decimal("10"),
    "total_assets": Decimal("1000"),
    "tangible_assets": Decimal("500"),
    "outstanding_shares": Decimal("100"),
    "deposit_components": {"interest_bearing_securities": Decimal("0")},
    "debt_components": {"finance_leases": Decimal("0")},
}


class Stub(StatementDatedCap, DataProvider):
    def __init__(self, balance_sheet_date=date(2026, 9, 30), share_classes=None, **overrides):
        self.figures = {**CLEAN, **overrides}
        self.balance_sheet_date = balance_sheet_date
        self.share_classes = share_classes

    def get_company_profile(self, ticker):
        return CompanyProfile(ticker=ticker, name="Clean Co", sector="Technology", industry="Services-Prepackaged Software")

    def get_financials(self, ticker):
        return Financials(**self.figures, as_of=str(self.balance_sheet_date),
                          balance_sheet_date=self.balance_sheet_date, share_classes=self.share_classes)


def screen(stub=None, **engine_kwargs):
    engine = ScreenEngine(stub or Stub(), today=TODAY, **engine_kwargs)
    return engine.screen("T", shares_held=Decimal("10"), fail_on_insufficient_data=False)


# The rulebook itself

def test_every_variant_cites_a_source_or_says_it_has_none():
    for point, spec in load_rulebook()["decision_points"].items():
        for name, variant in spec["variants"].items():
            assert variant["citations"] or variant.get("pending_source"), f"{point}={name}"
            assert variant["description"]


def test_no_profile_uses_a_variant_pending_a_source():
    book = load_rulebook()
    for profile in book["profiles"].values():
        for point, name in profile["rulings"].items():
            assert not book["decision_points"][point]["variants"][name].get("pending_source")


def test_owner_default_follows_the_owner_s_rulings():
    rulings = resolve()
    assert rulings.profile == "owner_default"
    assert rulings.thresholds() == {
        "debt_to_market_cap": Decimal("0.30"),
        "deposits_to_market_cap": Decimal("0.30"),
        "non_perm_income_pct": Decimal("0.05"),
        "tangible_assets_pct": Decimal("0.30"),
    }
    assert rulings.value("headline_basis") == "both_must_pass"
    assert rulings.value("statement_age") == 18
    assert rulings.value("limit_comparison") == "inclusive"
    # Owner rulings 2026-12-23.
    assert rulings.value("market_cap_date") == "statement_date"
    assert rulings.value("deposits_scope") == "cash_plus_interest_bearing_securities"
    assert rulings.value("purification_share_basis") == "equal_weight"
    # Owner ruling 2026-12-31.
    assert rulings.value("debt_scope") == "borrowings_and_finance_leases"


# The stamp

def test_every_result_states_version_profile_and_each_ruling_with_its_citation():
    result = screen()
    assert result.methodology_version == load_rulebook()["methodology_version"]
    assert result.profile == "owner_default"
    assert set(result.rulings) == set(load_rulebook()["decision_points"])
    assert result.rulings["debt_threshold"] == {
        "variant": "aaoifi_30pct", "overridden": False, "value": "0.30", "description": "Interest-bearing debt at most 30%.",
        "citations": ["AAOIFI SS 21 §3/4/2"], "pending_source": None, "profile_deviation": None,
    }
    assert f"Methodology {result.methodology_version}, profile owner_default: " in result.report
    assert "debt_threshold=aaoifi_30pct (AAOIFI SS 21 §3/4/2)" in result.report


@pytest.mark.parametrize("stub", [
    Stub(market_cap=None),  # insufficient data
    Stub(balance_sheet_date=date(2020, 1, 1)),  # stale statements
])
def test_results_without_a_verdict_are_stamped_too(stub):
    result = screen(stub)
    assert result.status == "insufficient_data"
    assert result.profile == "owner_default" and result.rulings["headline_basis"]["variant"] == "both_must_pass"


def test_sector_exclusion_is_stamped():
    class Casino(Stub):
        def get_company_profile(self, ticker):
            return CompanyProfile(ticker=ticker, name="Casino Co", sector="Consumer", industry="Resorts & Casinos")

    result = screen(Casino())
    assert result.reason_codes == ["prohibited_activity"]
    assert result.methodology_version and result.profile == "owner_default"


# Errors

@pytest.mark.parametrize("kwargs, message", [
    ({"profile": "hanafi"}, "Unknown rulings profile 'hanafi'"),
    ({"rulings": {"debt_limit": "aaoifi_30pct"}}, "Unknown decision point 'debt_limit'"),
    ({"rulings": {"headline_basis": "either"}}, "Unknown variant 'either' for headline_basis"),
    ({"thresholds": {"debt_ratio": Decimal("0.3")}}, "Unknown threshold 'debt_ratio'"),
])
def test_unknown_names_raise(kwargs, message):
    with pytest.raises(ConfigurationError, match=message):
        ScreenEngine(Stub(), **kwargs)


def test_api_passes_profile_and_overrides_and_raises_on_unknown_names():
    result = screen_ticker("T", Stub(), rulings={"limit_comparison": "exclusive"}, fail_on_insufficient_data=False)
    assert result.rulings["limit_comparison"]["variant"] == "exclusive"
    assert result.rulings["limit_comparison"]["overridden"] is True
    assert "profile owner_default, limit_comparison overridden: " in result.report
    results = screen_many(["T"], Stub(), profile="owner_default", rulings={"headline_basis": "market_cap_only"})
    assert results[0].headline_basis == "market_cap_only"
    with pytest.raises(ConfigurationError):
        screen_ticker("T", Stub(), profile="nope")


# Custom thresholds

def test_custom_threshold_marks_the_profile_custom_and_drops_the_aaoifi_citation():
    result = screen(thresholds={"debt_to_market_cap": Decimal("0.25")})
    assert result.profile == "custom"
    debt = result.rulings["debt_threshold"]
    assert (debt["variant"], debt["value"], debt["citations"], debt["overridden"]) == ("custom", "0.25", [], True)
    assert "AAOIFI §3/4/2" not in result.citations
    assert "debt_threshold=custom (0.25): no source cited" in result.citations
    # The other limits keep their sources.
    assert "AAOIFI §3/4/3" in result.citations
    assert "profile custom" in result.report


def test_a_limit_cited_to_another_source_is_not_presented_as_aaoifi():
    result = screen(rulings={"debt_threshold": "thirty_three_pct"})
    assert "Pakistan Stock Exchange KMI indices notice PSX/N-244" in result.citations
    assert "AAOIFI §3/4/2" not in result.citations
    assert "AAOIFI §3/4/3" in result.citations


def test_a_threshold_equal_to_the_profile_value_stays_cited():
    result = screen(thresholds={"debt_to_market_cap": Decimal("0.3")})
    assert result.profile == "owner_default"
    assert result.rulings["debt_threshold"]["variant"] == "aaoifi_30pct"


# CLI

PAYLOAD = {"companies": {"T": {
    "profile": {"name": "Clean Co", "sector": "Technology", "industry": "Services-Prepackaged Software"},
    "financials": {**{k: str(v) for k, v in CLEAN.items() if k not in ("deposit_components", "debt_components")},
                   "interest_bearing_debt": "300", "interest_bearing_securities": "0", "finance_leases": "0",
                   "as_of": "2026-09-30", "balance_sheet_date": "2026-09-30", "market_cap_date": "2026-09-30"},
}}}


def run_cli(monkeypatch, capsys, *args):
    monkeypatch.setattr(sys, "argv", ["sharia-screener", "--ticker", "T", "--json", json.dumps(PAYLOAD), *args])
    main()
    return json.loads(capsys.readouterr().out)["results"][0]


def test_cli_default_profile_is_stamped(monkeypatch, capsys):
    result = run_cli(monkeypatch, capsys)
    assert (result["status"], result["profile"]) == ("compliant", "owner_default")
    assert result["rulings"]["limit_comparison"]["citations"][0] == "Owner ruling 2026-12-17 (docs/OWNER-DECISIONS.md) Limits"


def test_cli_ruling_override(monkeypatch, capsys):
    result = run_cli(monkeypatch, capsys, "--profile", "owner_default", "--ruling", "limit_comparison=exclusive")
    assert result["status"] == "non_compliant"
    assert result["rulings"]["limit_comparison"]["variant"] == "exclusive"


@pytest.mark.parametrize("args, message", [
    (["--profile", "nope"], "Unknown rulings profile 'nope'"),
    (["--ruling", "limit_comparison"], "--ruling must be DECISION_POINT=VARIANT"),
    (["--ruling", "limit_comparison=sometimes"], "Unknown variant 'sometimes'"),
    (["--ruling", "limit_comparison=inclusive", "--ruling", "limit_comparison=exclusive"], "more than once"),
])
def test_cli_rejects_bad_rulings(monkeypatch, capsys, args, message):
    monkeypatch.setattr(sys, "argv", ["sharia-screener", "--ticker", "T", "--json", json.dumps(PAYLOAD), *args])
    with pytest.raises(SystemExit, match=message):
        main()


def test_the_former_tangible_minimum_cites_the_owner_not_aaoifi():
    # 0.3333 is only near AAOIFI's one third (docs/RULINGS.md §6): it is the owner's approximation.
    result = screen(rulings={"tangible_assets_minimum": "one_third_4dp"})
    assert "Owner ruling 2026-12-17 (docs/OWNER-DECISIONS.md) Tangible assets minimum (0.3333, the default until 2026-12-23)" in result.citations
    assert "AAOIFI §3/1 note, Basis B item 18" not in result.citations
