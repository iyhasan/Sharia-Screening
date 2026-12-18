"""Selectable rulings: the rulebook in data/rulings.json and the choice a screen runs under.

Each decision point has named variants, each citing its source; a profile picks one
variant per decision point. A variant with no source yet (pending_source) can only be
chosen by an explicit override and is never part of a profile. A variant the engine
cannot compute from the data it has (unsupported) cannot be chosen at all: choosing it
raises, so nothing else is computed in its place.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Mapping, Optional

from sharia_screener.exceptions import ConfigurationError

RULEBOOK_PATH = Path(__file__).parent / "data" / "rulings.json"
DEFAULT_PROFILE = "owner_default"
CUSTOM_PROFILE = "custom"
CUSTOM_VARIANT = "custom"
# How a citation read only in a mirror copy, or only as reported by others, is marked.
# OWNER is the owner's own ruling, not a fiqh source; its name says so.
STATUS_NOTES = {"P": "", "PM": " (mirror copy)", "S": " (secondary, unverified)", "OWNER": ""}
# Every profile deviation says which way it cuts against the profile's source.
DEVIATION_DIRECTIONS = ("Stricter", "Looser", "Either way")


def _parse(kind: str, text: str):
    if kind == "threshold":
        if text == "none":
            return None
        if "/" in text:
            numerator, denominator = text.split("/")
            return Decimal(numerator) / Decimal(denominator)
        return Decimal(text)
    if kind == "value":
        return int(text)
    return text


def _cite(citation: dict, sources: dict) -> str:
    source = sources[citation["key"]]
    return f"{source['name']} {citation['clause']}{STATUS_NOTES[source['status']]}"


def _profile_rulings(book: dict, name: str) -> dict:
    spec = book["profiles"][name]
    base = _profile_rulings(book, spec["extends"]) if "extends" in spec else {}
    return {**base, **spec["rulings"]}


def _check_variant(book: dict, point: str, name: str, variant: dict) -> None:
    for citation in variant["citations"]:
        if citation.get("key") not in book["sources"]:
            raise ConfigurationError(f"Rulebook variant {point}={name} cites a source not in the register: {citation}")
    if not variant["citations"] and not variant.get("pending_source"):
        raise ConfigurationError(f"Rulebook variant {point}={name} has neither a citation nor pending_source")
    for implied, implied_name in variant.get("implies", {}).items():
        if implied_name not in book["decision_points"][implied]["variants"]:
            raise ConfigurationError(f"Rulebook variant {point}={name} implies unknown {implied}={implied_name}")


def _check_profile(book: dict, profile: str) -> None:
    points = book["decision_points"]
    rulings = _profile_rulings(book, profile)
    if set(rulings) != set(points):
        raise ConfigurationError(f"Rulebook profile {profile} must choose a variant for every decision point")
    for point, name in rulings.items():
        variant = points[point]["variants"].get(name)
        if variant is None:
            raise ConfigurationError(f"Rulebook profile {profile} names unknown variant {point}={name}")
        for flag in ("pending_source", "unsupported"):
            if variant.get(flag):
                raise ConfigurationError(f"Rulebook profile {profile} uses {point}={name}, which is {flag}")
        for implied, implied_name in variant.get("implies", {}).items():
            if rulings[implied] != implied_name:
                raise ConfigurationError(f"Rulebook profile {profile}: {point}={name} needs {implied}={implied_name}")
    for point, note in book["profiles"][profile].get("deviations", {}).items():
        if point not in points:
            raise ConfigurationError(f"Rulebook profile {profile} notes unknown decision point {point}")
        if not note.startswith(DEVIATION_DIRECTIONS):
            raise ConfigurationError(f"Rulebook profile {profile}: the {point} deviation must say which way it cuts")


@lru_cache(maxsize=None)
def load_rulebook(path: Path = RULEBOOK_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        book = json.load(fh)
    for key, source in book["sources"].items():
        if source["status"] not in STATUS_NOTES:
            raise ConfigurationError(f"Rulebook source {key} has unknown status {source['status']}")
    for point, spec in book["decision_points"].items():
        for name, variant in spec["variants"].items():
            _check_variant(book, point, name, variant)
    for profile in book["profiles"]:
        _check_profile(book, profile)
    return book


@dataclass(frozen=True)
class Decision:
    variant: str
    value: object
    description: str
    citations: tuple
    pending_source: Optional[str] = None

    def as_dict(self, text: str, overridden: bool, deviation: Optional[str]) -> dict:
        return {
            "variant": self.variant,
            "overridden": overridden,
            "value": text,
            "description": self.description,
            "citations": list(self.citations),
            "pending_source": self.pending_source,
            "profile_deviation": deviation,
        }


@dataclass(frozen=True)
class Rulings:
    methodology_version: str
    profile: str
    overrides: dict
    decisions: dict
    value_text: dict
    changed: frozenset = frozenset()
    # Where the profile's source does it another way the engine cannot follow, keyed by point.
    deviations: Optional[dict] = None

    def value(self, point: str):
        return self.decisions[point].value

    def thresholds(self) -> dict:
        points = load_rulebook()["decision_points"]
        return {
            spec["threshold_key"]: self.decisions[point].value
            for point, spec in points.items()
            if spec["kind"] == "threshold"
        }

    def stamp(self) -> dict:
        # Overridden: chosen apart from the profile, by name, by implication or by a custom threshold.
        stamp = {}
        for point, d in self.decisions.items():
            overridden = point in self.changed or d.variant == CUSTOM_VARIANT
            deviation = None if overridden else (self.deviations or {}).get(point)
            stamp[point] = d.as_dict(self.value_text[point], overridden, deviation)
        return stamp


def resolve(
    profile: Optional[str] = None,
    overrides: Optional[Mapping[str, str]] = None,
    thresholds: Optional[Mapping[str, Decimal]] = None,
) -> Rulings:
    """The rulings for a profile, per-decision overrides (variant names) and custom thresholds.

    Unknown profile, decision point, variant or threshold names raise ConfigurationError,
    and so does an unsupported variant. A threshold that differs from the chosen
    variant's value makes that decision 'custom' (no citation) and the profile 'custom'.
    """
    book = load_rulebook()
    points = book["decision_points"]
    profile = profile or DEFAULT_PROFILE
    if profile not in book["profiles"]:
        raise ConfigurationError(f"Unknown rulings profile {profile!r}; known: {', '.join(sorted(book['profiles']))}")
    chosen = _profile_rulings(book, profile)
    base = dict(chosen)
    overrides = dict(overrides or {})
    for point, name in overrides.items():
        if point not in points:
            raise ConfigurationError(f"Unknown decision point {point!r}; known: {', '.join(sorted(points))}")
        if name not in points[point]["variants"]:
            known = ", ".join(sorted(points[point]["variants"]))
            raise ConfigurationError(f"Unknown variant {name!r} for {point}; known: {known}")
        chosen[point] = name
    for point, name in overrides.items():
        for implied, implied_name in points[point]["variants"][name].get("implies", {}).items():
            if implied in overrides and overrides[implied] != implied_name:
                raise ConfigurationError(f"{point}={name} needs {implied}={implied_name}, not {overrides[implied]}")
            chosen[implied] = implied_name
    for point, name in chosen.items():
        reason = points[point]["variants"][name].get("unsupported")
        if reason:
            raise ConfigurationError(f"{point}={name} is not supported: {reason}")

    sources = book["sources"]
    decisions, texts = {}, {}
    for point, name in chosen.items():
        kind, variant = points[point]["kind"], points[point]["variants"][name]
        decisions[point] = Decision(
            variant=name,
            value=_parse(kind, variant["value"]),
            description=variant["description"],
            citations=tuple(_cite(c, sources) for c in variant["citations"]),
            pending_source=variant.get("pending_source"),
        )
        texts[point] = variant["value"]
    changed = {point for point, name in chosen.items() if name != base[point]}

    by_key = {spec["threshold_key"]: point for point, spec in points.items() if spec["kind"] == "threshold"}
    for key, value in (thresholds or {}).items():
        if key not in by_key:
            raise ConfigurationError(f"Unknown threshold {key!r}; known: {', '.join(sorted(by_key))}")
        point = by_key[key]
        value = Decimal(value)
        if value != decisions[point].value:
            decisions[point] = Decision(
                variant=CUSTOM_VARIANT,
                value=value,
                description="Limit supplied by the caller.",
                citations=(),
                pending_source="Caller-supplied threshold; no source cited.",
            )
            texts[point] = str(value)
            profile = CUSTOM_PROFILE
    deviations = book["profiles"].get(profile, {}).get("deviations", {})
    return Rulings(book["methodology_version"], profile, overrides, decisions, texts, frozenset(changed), deviations)
