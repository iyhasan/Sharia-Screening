"""Selectable rulings: the rulebook in data/rulings.json and the choice a screen runs under.

Each decision point has named variants, each citing its source; a profile picks one
variant per decision point. A variant with no source yet (pending_source) can only be
chosen by an explicit override and is never part of a profile.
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


def _parse(kind: str, text: str):
    if kind == "threshold":
        if "/" in text:
            numerator, denominator = text.split("/")
            return Decimal(numerator) / Decimal(denominator)
        return Decimal(text)
    if kind == "value":
        return int(text)
    return text


def _cite(citation: dict) -> str:
    return f"{citation['source']} {citation['clause']}"


@lru_cache(maxsize=None)
def load_rulebook(path: Path = RULEBOOK_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        book = json.load(fh)
    points = book["decision_points"]
    for point, spec in points.items():
        for name, variant in spec["variants"].items():
            if not variant["citations"] and not variant.get("pending_source"):
                raise ConfigurationError(f"Rulebook variant {point}={name} has neither a citation nor pending_source")
    for profile, spec in book["profiles"].items():
        if set(spec["rulings"]) != set(points):
            raise ConfigurationError(f"Rulebook profile {profile} must choose a variant for every decision point")
        for point, name in spec["rulings"].items():
            variant = points[point]["variants"].get(name)
            if variant is None:
                raise ConfigurationError(f"Rulebook profile {profile} names unknown variant {point}={name}")
            if variant.get("pending_source"):
                raise ConfigurationError(f"Rulebook profile {profile} uses {point}={name}, which has no source yet")
    return book


@dataclass(frozen=True)
class Decision:
    variant: str
    value: object
    description: str
    citations: tuple
    pending_source: Optional[str] = None

    def as_dict(self, text: str, overridden: bool) -> dict:
        return {
            "variant": self.variant,
            "overridden": overridden,
            "value": text,
            "description": self.description,
            "citations": list(self.citations),
            "pending_source": self.pending_source,
        }


@dataclass(frozen=True)
class Rulings:
    methodology_version: str
    profile: str
    overrides: dict
    decisions: dict
    value_text: dict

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
        # Overridden: chosen apart from the profile, by name or by a custom threshold.
        return {
            point: d.as_dict(self.value_text[point], point in self.overrides or d.variant == CUSTOM_VARIANT)
            for point, d in self.decisions.items()
        }


def resolve(
    profile: Optional[str] = None,
    overrides: Optional[Mapping[str, str]] = None,
    thresholds: Optional[Mapping[str, Decimal]] = None,
) -> Rulings:
    """The rulings for a profile, per-decision overrides (variant names) and custom thresholds.

    Unknown profile, decision point, variant or threshold names raise ConfigurationError.
    A threshold that differs from the chosen variant's value makes that decision
    'custom' (no citation) and the profile 'custom'.
    """
    book = load_rulebook()
    points = book["decision_points"]
    profile = profile or DEFAULT_PROFILE
    if profile not in book["profiles"]:
        raise ConfigurationError(f"Unknown rulings profile {profile!r}; known: {', '.join(sorted(book['profiles']))}")
    chosen = dict(book["profiles"][profile]["rulings"])
    overrides = dict(overrides or {})
    for point, name in overrides.items():
        if point not in points:
            raise ConfigurationError(f"Unknown decision point {point!r}; known: {', '.join(sorted(points))}")
        if name not in points[point]["variants"]:
            known = ", ".join(sorted(points[point]["variants"]))
            raise ConfigurationError(f"Unknown variant {name!r} for {point}; known: {known}")
        chosen[point] = name

    decisions, texts = {}, {}
    for point, name in chosen.items():
        kind, variant = points[point]["kind"], points[point]["variants"][name]
        decisions[point] = Decision(
            variant=name,
            value=_parse(kind, variant["value"]),
            description=variant["description"],
            citations=tuple(_cite(c) for c in variant["citations"]),
            pending_source=variant.get("pending_source"),
        )
        texts[point] = variant["value"]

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
    return Rulings(book["methodology_version"], profile, overrides, decisions, texts)
