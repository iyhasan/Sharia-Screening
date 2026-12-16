from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from sharia_screener.models import CompanyProfile

TABLE_PATH = Path(__file__).parent / "data" / "industry_classification.json"


def _normalize(label: str) -> str:
    # Yahoo has written its labels both as "Banks—Regional" and "Banks - Regional".
    label = re.sub(r"\s*[—–]\s*", " - ", label)
    return re.sub(r"\s+", " ", label).strip().lower()


@lru_cache(maxsize=None)
def load_table(path: Path = TABLE_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        table = json.load(fh)
    labels = {}
    for code, entry in table["sic"].items():
        labels.setdefault(_normalize(entry["title"]), ("sic", code, entry))
    for label, entry in table["yahoo_industry"].items():
        labels[_normalize(label)] = ("yahoo_industry", label, entry)
    return {"sic": table["sic"], "labels": labels}


def _match(source: str, key: str, entry: dict) -> dict:
    match = {"source": source, "key": key}
    match.update(entry)
    return match


def classify_industry(profile: CompanyProfile, table: dict | None = None) -> list[dict]:
    """Every table entry the profile's SIC code and industry labels hit, plus an
    "unmapped" match for each code or label the table does not know."""
    table = table or load_table()
    matches = []
    code = (profile.sic_code or "").strip()
    if code:
        key = code.lstrip("0") or "0"
        entry = table["sic"].get(key)
        matches.append(
            _match("sic", key, entry) if entry else
            {"source": "sic", "key": key, "classification": "unmapped"}
        )
    # The unified provider joins the SEC SIC description and the Yahoo label with "; ".
    for label in (profile.industry or "").split(";"):
        if not label.strip():
            continue
        found = table["labels"].get(_normalize(label))
        if found is None:
            matches.append({"source": "industry_label", "key": label.strip(), "classification": "unmapped"})
            continue
        match = _match(*found)
        if not any(m["source"] == match["source"] and m["key"] == match["key"] for m in matches):
            matches.append(match)
    if not matches:
        matches.append({"source": "none", "key": "", "classification": "unmapped"})
    return matches


def describe(match: dict) -> str:
    label = match.get("title") or match["key"]
    if match["source"] == "sic":
        label = f"SIC {match['key']} {label}".strip()
    text = f"{label} -> {match['classification']}"
    if match.get("clause"):
        text += f" ({match['clause']})"
    if match.get("status"):
        text += f" [{match['status']}]"
    return text
