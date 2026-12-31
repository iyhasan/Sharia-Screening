"""Plain explanations of the rules a screen runs under, with links to their sources."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Mapping, Optional

from sharia_screener.rulings import STATUS_NOTES, load_rulebook, resolve

GUIDE_PATH = Path(__file__).parent / "data" / "guide.json"


@lru_cache(maxsize=None)
def load_guide(path: Path = GUIDE_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _source(key: str, clause: str = "") -> dict:
    source, about = load_rulebook()["sources"][key], load_guide()["sources"][key]
    return {"name": source["name"], "clause": f"{clause}{STATUS_NOTES[source['status']]}".strip(),
            "group": about["group"], "url": about.get("url")}


def rules_guide(profile: Optional[str] = None, overrides: Optional[Mapping[str, str]] = None) -> list:
    """Each rule of the profile: what it says, why, whether it is this project's own choice, and its sources.

    A variant without a plain explanation keeps the rulebook's description, and its choice is None.
    """
    points = load_rulebook()["decision_points"]
    decisions = resolve(profile, overrides).decisions
    rules = []
    for rule in load_guide()["rules"]:
        point, variant = rule["point"], decisions[rule["point"]].variant
        text = rule["variants"].get(variant, {})
        citations = points[point]["variants"][variant]["citations"]
        rules.append({
            "point": point, "variant": variant, "title": rule["title"],
            "rule": text.get("rule") or decisions[point].description, "why": text.get("why", ""),
            "choice": text.get("choice"),
            "sources": [_source(c["key"], c["clause"]) for c in citations if not c["key"].startswith("OWNER")]
            + [_source(k) for k in text.get("also", [])],
            "differs": [_source(k) for k in text.get("differs", [])],
        })
    return rules


def guide_text(profile: Optional[str] = None, overrides: Optional[Mapping[str, str]] = None) -> str:
    groups, lines = load_guide()["groups"], []
    for rule in rules_guide(profile, overrides):
        lines.append(rule["title"] + (" (this project's choice, not a scholar's ruling)" if rule["choice"] else ""))
        lines += [f"  {text}" for text in (rule["rule"], rule["why"]) if text]
        for label, sources in (("Source", rule["sources"]), ("Rules otherwise", rule["differs"])):
            lines += [f"  {label}, {groups[s['group']]}: {' '.join(filter(None, (s['name'], s['clause'], s['url'])))}" for s in sources]
        lines.append("")
    return "\n".join(lines).rstrip()
