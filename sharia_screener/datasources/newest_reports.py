"""Adds the 10-K and 10-Q reports missing from SEC's companyfacts when that feed runs behind the filings.

For some companies (Prologis, NextEra, Duke) companyfacts lacks a report that was filed weeks
before, so an earlier quarter would be screened. The report's own XBRL holds the same facts.
"""
from __future__ import annotations

from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.datasources.statement_lines import reported

FORMS = ("10-K", "10-Q", "10-KT")


def _latest_in_feed(payload: dict) -> str:
    units = payload.get("facts", {}).get("us-gaap", {}).get("Assets", {}).get("units", {})
    return max((e.get("end") or "" for entries in units.values() for e in entries), default="")


def _entries(filing, filed: str):
    """(taxonomy, tag, unit, entry) of every figure for the whole company, as companyfacts lays it out."""
    groups = {}
    for fact in filing.facts:
        if not fact.dimensions and fact.concept.partition(":")[0] in ("us-gaap", "dei"):
            groups.setdefault((fact.concept, fact.start, fact.end, fact.unit), []).append(fact)
    for (concept, start, end, unit), facts in groups.items():
        value = reported(facts, concept, start, end, unit)
        # Two figures that disagree are both kept, so the reader sees the conflict.
        for val in [value] if value is not None else sorted({f.value for f in facts}):
            entry = {"end": end, "val": val, "accn": filing.accession, "form": filing.form, "filed": filed,
                     "fp": "FY" if filing.form.startswith("10-K") else "Q"}
            yield (*concept.split(":", 1), unit, {**entry, "start": start} if start else entry)


def with_newest_reports(payload: dict, sec, cik: str) -> dict:
    latest = _latest_in_feed(payload)
    if not latest:
        return payload
    recent = sec._fetch_json(sec.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {})
    rows = zip(*(recent.get(k, []) for k in ("reportDate", "filingDate", "form", "accessionNumber")))
    facts, notes = {taxonomy: dict(tags) for taxonomy, tags in payload["facts"].items()}, []
    # Every report the feed lacks, not only the last: the share count on the cover of the one before may be needed.
    for period, filed, form, accession in sorted(r for r in rows if r[2] in FORMS and (r[0] or "") > latest):
        filing = SecFilingSource(sec)._load(cik, form, accession, period)
        if filing is None:
            continue
        for taxonomy, tag, unit, entry in _entries(filing, filed):
            known = facts.setdefault(taxonomy, {}).get(tag, {})
            units = dict(known.get("units", {}))
            units[unit] = [*units.get(unit, []), entry]
            facts[taxonomy][tag] = {**known, "units": units}
        notes.append(f"SEC {form} {accession} for {period} was read from the filing itself: "
                     f"SEC's data feed ends at {latest}")
    return {**payload, "facts": facts, "filer_notes": [*payload.get("filer_notes", []), *notes]} if notes else payload
