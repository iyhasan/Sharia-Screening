import subprocess
import sys

from sharia_screener.guide import guide_text, load_guide, rules_guide
from sharia_screener.rulings import load_rulebook, resolve


def test_every_rule_of_the_default_profile_is_explained_once():
    points = [r["point"] for r in rules_guide()]
    assert sorted(points) == sorted(load_rulebook()["decision_points"])
    assert all(isinstance(r["choice"], bool) and r["rule"] for r in rules_guide())


def test_guide_names_only_variants_and_sources_the_rulebook_has():
    book, guide = load_rulebook(), load_guide()
    assert set(guide["sources"]) == {k for k in book["sources"] if not k.startswith("OWNER")}
    assert all(s["group"] in guide["groups"] and s.get("url", "https://").startswith("https://") for s in guide["sources"].values())
    for rule in guide["rules"]:
        assert set(rule["variants"]) <= set(book["decision_points"][rule["point"]]["variants"])


def test_a_rule_the_owner_ruled_on_is_marked_as_a_choice():
    points = load_rulebook()["decision_points"]
    for r in rules_guide():
        if any(c["key"].startswith("OWNER") for c in points[r["point"]]["variants"][r["variant"]]["citations"]):
            assert r["choice"] is True, r["point"]


def test_the_owners_file_is_never_given_as_a_source():
    assert "OWNER-DECISIONS" not in guide_text()


def test_another_variant_falls_back_to_the_rulebooks_words():
    rule = next(r for r in rules_guide(overrides={"debt_threshold": "zero"}) if r["point"] == "debt_threshold")
    assert rule["rule"] == resolve(overrides={"debt_threshold": "zero"}).decisions["debt_threshold"].description
    assert rule["choice"] is None


def test_cli_prints_the_guide_without_a_ticker():
    done = subprocess.run([sys.executable, "-m", "sharia_screener.cli", "--guide"], capture_output=True, text=True, check=True)
    assert "Tangible assets minimum" in done.stdout and "https://aaoifi.com/" in done.stdout
