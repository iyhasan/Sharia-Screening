from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path

from sharia_screener import cited_sales
from sharia_screener.exceptions import ValidationError
from sharia_screener.models import CompanyProfile

TABLE_PATH = Path(__file__).parent / "data" / "industry_classification.json"
EXCLUSIONS_PATH = Path(__file__).parent / "data" / "excluded_companies.json"
EMPLOYERS_PATH = Path(__file__).parent / "data" / "employer_codes.json"
_REVIEW_FIELDS = ("name", "tickers", "classification", "category", "reason", "sources", "status")
_REVIEW_VALUES = {
    "classification": ("prohibited", "mixed", "permitted", "review"),
    "status": ("proposed", "approved"),
}


def _normalize(label: str) -> str:
    # Sources write one label many ways: "Beverages - Brewers", "Beverages-Brewers",
    # "Banks—Regional", "Wineries and Distilleries", "Resorts &amp; Casinos". Compare words only, ignoring "&" / "and".
    label = html.unescape(label).lower()
    words = re.sub(r"[^a-z0-9]+", " ", label.replace("&", " ")).split()
    return " ".join(w for w in words if w != "and")


def normalize_sic(code) -> str:
    """SIC code as its table key: '02082', 2082 and '2082.0' are all '2082'.
    Anything that is not a whole number is returned stripped, and stays unmapped."""
    text = str(code if code is not None else "").strip()
    match = re.fullmatch(r"0*(\d+)(?:\.0*)?", text)
    if not match:
        return text
    return match.group(1)


@lru_cache(maxsize=None)
def load_table(path: Path = TABLE_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        table = json.load(fh)
    labels = {}
    for code, entry in table["sic"].items():
        labels.setdefault(_normalize(entry["title"]), ("sic", code, entry))
    return {"sic": table["sic"], "labels": labels}


def _profile_sources(profile: CompanyProfile) -> list[dict]:
    if profile.industry_sources:
        return profile.industry_sources
    sources = []
    if normalize_sic(profile.sic_code):
        sources.append({"from": "profile", "sic": profile.sic_code})
    if (profile.industry or "").strip():
        sources.append({"from": "profile", "label": profile.industry})
    return sources


def _label_matches(label: str, table: dict) -> list[tuple]:
    found = table["labels"].get(_normalize(label))
    if found:
        return [found]
    # Labels joined with ";" (older unified profiles, hand-written JSON). Split only
    # when the whole text is not a label itself: SIC 3430's title contains a ";".
    parts = [p.strip() for p in label.split(";") if p.strip()]
    if len(parts) < 2:
        return [("industry_label", label.strip(), None)]
    return [m for part in parts for m in _label_matches(part, table)]


def classify_industry(profile: CompanyProfile, table: dict | None = None) -> list[dict]:
    """Every table entry the profile's SIC codes and industry labels hit, plus an
    "unmapped" match for each code or label the table does not know. Each match
    names in "from" the data source(s) that supplied it."""
    table = table or load_table()
    matches = []

    def add(source, key, entry, origin):
        for match in matches:
            if match["source"] == source and match["key"] == key:
                if origin not in match["from"].split("; "):
                    match["from"] += "; " + origin
                return
        match = {"source": source, "key": key}
        match.update(entry or {"classification": "unmapped"})
        match["from"] = origin
        matches.append(match)

    for item in _profile_sources(profile):
        origin = item["from"]
        if "sic" in item:
            key = normalize_sic(item["sic"])
            if key:
                add("sic", key, table["sic"].get(key), origin)
        if (item.get("label") or "").strip():
            for source, key, entry in _label_matches(item["label"], table):
                add(source, key, entry, origin)
    if not matches:
        matches.append({"source": "none", "key": "", "classification": "unmapped", "from": "none"})
    return matches


@lru_cache(maxsize=None)
def load_exclusions(path: Path = EXCLUSIONS_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["companies"]


def excluded_company(profile: CompanyProfile, companies: dict | None = None) -> list[dict]:
    """A prohibited match for each listed company the profile is, by CIK or ticker.
    Either is enough: a ticker reused by another company is excluded wrongly, which
    is safer than missing a listed company whose source gave no CIK."""
    companies = load_exclusions() if companies is None else companies
    cik = (profile.cik or "").strip().lstrip("0")
    matches = []
    for key, entry in companies.items():
        by = []
        if cik and cik == key.lstrip("0"):
            by.append(f"CIK {cik}")
        if profile.ticker.upper() in entry["tickers"]:
            by.append(f"ticker {profile.ticker.upper()}")
        if by:
            matches.append({
                "source": "company_list", "key": key, "title": entry["name"],
                "classification": "prohibited", "category": entry["category"],
                "clause": entry["clause"], "reason": entry["reason"],
                "status": entry["status"], "sources": entry["sources"],
                "from": "excluded_companies.json by " + " and ".join(by),
            })
    return matches


@lru_cache(maxsize=None)
def load_employer_codes(path: Path = EMPLOYERS_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def employer_code(profile: CompanyProfile, table: dict | None = None) -> list[dict]:
    """The industry code the company gave the Labor Department, when it is one that counts
    against it (owner's decision 2026-12-31). Joined on the US tax number.

    A prohibited code on only a smaller benefit plan is part of the business, not the
    business, so it asks for a revenue check instead of excluding."""
    ein = re.sub(r"[^0-9]", "", profile.ein or "")
    if not ein.strip("0"):
        return []
    table = table or load_employer_codes()
    found = table["employers"].get(ein.zfill(9))
    if not found:
        return []
    code, share, name = found
    match = {"source": "employer_code", "key": code, **table["codes"][code]}
    if share == "part" and match["classification"] == "prohibited":
        match["classification"] = "mixed"
        match["reason"] = "Only a smaller benefit plan gives this code. " + match["reason"]
        match.pop("clause", None)
    match["sources"] = [{"title": table["source"]["title"], "url": table["source"]["url"]}]
    match["from"] = f"Form 5500 of {name} (EIN {ein.zfill(9)})"
    return [match]


def check_company_reviews(reviews: dict | None) -> dict:
    """The caller's readings of single companies, keyed by SEC CIK (docs/COMPANY-REVIEWS.md).

    Checked in full before any screen: an approved entry can let a company through,
    so a misspelt field must stop the run rather than be skipped."""
    if reviews is None:
        return {}
    if not isinstance(reviews, dict):
        raise ValidationError("Company reviews must be a mapping of SEC CIK to entry")
    checked = {}
    for key, entry in reviews.items():
        cik = str(key).strip().lstrip("0")
        if not re.fullmatch(r"[0-9]+", cik):
            raise ValidationError(f"Company review key {key!r} is not an SEC CIK")
        if cik in checked:
            raise ValidationError(f"Company reviews give CIK {cik} more than once")
        if not isinstance(entry, dict):
            raise ValidationError(f"Company review {key} is not a mapping")
        needed = _REVIEW_FIELDS + {"prohibited": ("clause",), "review": ("flag",)}.get(entry.get("classification"), ())
        missing = [f for f in needed if not entry.get(f)]
        if missing:
            raise ValidationError(f"Company review {key} lacks {', '.join(missing)}")
        for field, allowed in _REVIEW_VALUES.items():
            if entry[field] not in allowed:
                raise ValidationError(f"Company review {key}: {field} must be one of {', '.join(allowed)}")
        if not isinstance(entry["tickers"], (list, tuple)):
            raise ValidationError(f"Company review {key}: tickers must be a list")
        if not isinstance(entry["sources"], (list, tuple)) or not all(
            isinstance(s, dict) and s.get("title") and (s.get("url") or s.get("ref")) for s in entry["sources"]
        ):
            raise ValidationError(f"Company review {key}: each source needs a title and a url or ref")
        checked[cik] = {**entry, "tickers": [str(t).upper() for t in entry["tickers"]]}
        if "prohibited_sales" in entry:
            if entry["classification"] != "mixed":
                raise ValidationError(f"Company review {key}: only a mixed entry takes prohibited_sales")
            checked[cik]["prohibited_sales"] = cited_sales.check(key, entry["prohibited_sales"])
    return checked


def company_review(profile: CompanyProfile, companies: dict) -> list[dict]:
    """What the caller's checked reviews say the company does.

    A prohibited entry matches by CIK or ticker, like the exclusion list. Any other
    entry needs the CIK: a reused ticker must not hand one company another's clearance."""
    cik = (profile.cik or "").strip().lstrip("0")
    for key, entry in companies.items():
        by_cik = bool(cik) and cik == key
        by_ticker = entry["classification"] == "prohibited" and profile.ticker.upper() in entry["tickers"]
        if by_cik or by_ticker:
            match = {"source": "company_review", "key": key, "title": entry["name"]}
            match.update({k: v for k, v in entry.items() if k not in ("name", "tickers")})
            match["from"] = "company_reviews by " + ("CIK" if by_cik else "ticker")
            return [match]
    return []


def needs_revenue_check(matches: list[dict]) -> bool:
    """A mixed industry, unless the company's own approved entry says it is not mixed."""
    approved = [m for m in matches if m["source"] == "company_review"
                and m["status"] == "approved" and m["classification"] != "review"]
    matches = approved or matches
    return any(m["classification"] == "mixed" for m in matches)


def industry_unknown(matches: list[dict]) -> str:
    """Why the matches do not identify the company's industry, or "" if they do.

    Owner ruling 2026-12-17: a stock with no industry never passes the sector screen.
    A mixed SIC code alone is not an industry either: SIC 7011 covers hotels and
    casino resorts alike, and only the company's own report can tell them apart. A
    reading of that report counts once the caller marks it approved."""
    # A weapons entry is only a flag: it says nothing about the rest of the business. An
    # employer code can only count against a company, so it never identifies one either.
    matches = [m for m in matches if m["source"] != "employer_code"
               and (m["source"], m["classification"]) != ("company_review", "review")]
    review = [m for m in matches if m["source"] == "company_review"]
    if review:
        if review[0]["status"] == "approved":
            # This project's precaution, not a scholar's ruling: "part of it is prohibited" clears nothing
            # until the part is known.
            if review[0]["classification"] == "mixed" and not review[0].get("prohibited_sales"):
                return "its review says part of the business is prohibited and cites no sales figures for it"
            return ""
        return "it has a company review that is not approved yet"
    known = [m for m in matches if m["classification"] != "unmapped"]
    if not known:
        if matches and matches[0]["source"] == "none":
            return "no source gave an industry"
        return "no source gave an industry the table knows"
    if all(m["source"] == "sic" and m["classification"] == "mixed" for m in known):
        return "only a mixed SIC code, which cannot tell a permitted business from a prohibited one"
    return ""


def describe(match: dict) -> str:
    label = match.get("title") or match["key"]
    if match["source"] == "sic":
        label = f"SIC {match['key']} {label}".strip()
    elif match["source"] == "employer_code":
        label = f"Labor Department code {match['key']} {label}"
    elif match["source"] == "company_list":
        label = f"Excluded company {label} (CIK {match['key'].lstrip('0')}): {match['reason']}"
    elif match["source"] == "company_review":
        label = f"Company review of {label} (CIK {match['key']}): {match['reason']}"
    text = f"{label} -> {match['classification']}"
    if match.get("clause"):
        text += f" ({match['clause']})"
    if match.get("status"):
        text += f" [{match['status']}]"
    if match.get("from"):
        text += f" from {match['from']}"
    if match.get("sources"):
        text += ", citing " + "; ".join(
            f"{s['title']} ({s.get('url') or s.get('ref')})" for s in match["sources"]
        )
    return text
