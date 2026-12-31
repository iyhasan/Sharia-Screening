"""Fills figures SEC companyfacts lacks from the filing for the same date or period, or leaves them unknown."""
from __future__ import annotations

from typing import Optional

from sharia_screener.datasources import balance_sheet, filed_figures
from sharia_screener.datasources.sec_filing_source import Filing, SecFilingSource
from sharia_screener.exceptions import UpstreamDataError


def fill(ticker: str, sec_fin: dict, filings: SecFilingSource) -> list:
    """Adds the figures to sec_fin and returns the notes that say where each came from."""
    cik, notes = sec_fin.get("cik"), []
    if cik is None:
        return notes
    try:
        _balance_sheet(ticker, cik, sec_fin, filings, notes)
    except UpstreamDataError as exc:
        notes.append(f"the SEC filing behind a missing figure could not be read ({exc})")
    return notes


def _companyfacts_shape(filing: Filing) -> dict:
    """The filing's undimensioned us-gaap facts laid out as companyfacts gives them."""
    facts = {}
    for f in filing.facts:
        prefix, _, tag = f.concept.partition(":")
        if prefix == "us-gaap" and f.unit == "USD" and not f.dimensions:
            facts.setdefault(tag, {"units": {"USD": []}})["units"]["USD"].append(
                {"start": f.start, "end": f.end, "val": f.value})
    return facts


def _source(filing: Filing, entry: dict) -> str:
    return f"SEC {filing.form} {filing.accession}: {entry['source']} (checked against {entry['accession']})"


def _balance_sheet(ticker: str, cik: str, sec_fin: dict, filings: SecFilingSource, notes: list) -> None:
    on = sec_fin.get("balance_sheet_date")
    missing = {figure: entry for figure, key in (("property", "tangible_assets"), ("cash", "cash_equivalents"))
               if sec_fin.get(key) is None and (entry := filed_figures.entry_for(cik, figure))}
    if on is None or not missing:
        return
    filing, _ = filings.filing_for_period(ticker, on)
    if filing is None:
        notes.append(f"no SEC 10-K or 10-Q XBRL instance for {on} to read {', '.join(missing)} from")
        return
    facts, sec = _companyfacts_shape(filing), filings.sec
    for figure, entry in missing.items():
        try:
            value = filed_figures.read(filing, entry, None, on)
        except filed_figures.NotFiled as exc:
            notes.append(f"{figure} not read from SEC {filing.form} {filing.accession}: {exc}")
            continue
        name = filed_figures.label(entry)
        if figure == "property":
            sec_fin["tangible_assets"], sec_fin["tangible_assets_notes"] = sec.with_inventory_and_leases(
                facts, on, value, f"{name} {value}", [f"property read from {_source(filing, entry)}"])
        else:
            sec_fin["cash_equivalents"] = value
            notes.append(f"cash and cash equivalents {value} ({name}) read from {_source(filing, entry)}")
            (sec_fin["interest_bearing_securities"], sec_fin["securities_notes"],
             sec_fin["securities_problem"]) = balance_sheet.interest_bearing_securities(
                lambda tag: sec._instant(facts, [tag], on), lambda tag: sec._dated(facts, tag, on), value)
