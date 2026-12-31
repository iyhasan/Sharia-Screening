"""Fills figures SEC companyfacts lacks from the filing for the same date or period, or leaves them unknown."""
from __future__ import annotations

from typing import Optional

from sharia_screener.datasources import balance_sheet, filed_figures
from sharia_screener.datasources.filing_labels import shown_labels
from sharia_screener.datasources.sec_filing_source import Filing, SecFilingSource
from sharia_screener.exceptions import UpstreamDataError

# InterestAndOtherIncome is only an upper bound by definition, but some filers use it for a line
# they show as interest income alone (IDXX, FAST). Compared whole, never by part.
INTEREST_ONLY_LABELS = {"interest income"}


def fill(ticker: str, sec_fin: dict, filings: SecFilingSource) -> list:
    """Adds the figures to sec_fin and returns the notes that say where each came from."""
    cik, notes = sec_fin.get("cik"), []
    if cik is None:
        return notes
    try:
        _balance_sheet(ticker, cik, sec_fin, filings, notes)
        _interest_income(ticker, cik, sec_fin, filings, notes)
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


def _interest_income(ticker: str, cik: str, sec_fin: dict, filings: SecFilingSource, notes: list) -> None:
    detail = sec_fin.get("interest_income_detail")
    if detail is None or detail["status"] != "not_reported":
        return
    entries = {kind: entry for kind in ("interest_income", "interest_income_upper_bound")
               if (entry := filed_figures.entry_for(cik, kind))}
    bound = detail["upper_bound"]
    if not entries and not (bound and bound["tag"] == "InterestAndOtherIncome"):
        return
    start, end = sec_fin["income_period_start"], sec_fin["income_period_end"]
    filing = filings.latest_annual_filing(ticker)
    if filing is None or filing.report_date != end:
        filing, _ = filings.filing_for_period(ticker, end)
    if filing is None:
        return
    for kind, entry in entries.items():
        name = filed_figures.label(entry)
        if filing.accession != entry["accession"]:
            notes.append(f"{name} was read in {entry['accession']}, not in the latest SEC {filing.form} "
                         f"{filing.accession}: it is not used until it is checked there")
            continue
        try:
            value = filed_figures.read(filing, entry, start, end)
        except filed_figures.NotFiled as exc:
            notes.append(f"interest income not read from SEC {filing.form} {filing.accession}: {exc}")
            continue
        if kind == "interest_income":
            _report(detail, name, value, f"read from {_source(filing, entry)}")
        else:
            detail["upper_bound"] = {"tag": name, "value": value, "strict": True}
            notes.append(f"interest income is at most {value} ({name}), from {_source(filing, entry)}")
    if entries:
        return
    labels = shown_labels(filings.sec, filing, "us-gaap:InterestAndOtherIncome")
    if labels and labels <= INTEREST_ONLY_LABELS:
        _report(detail, bound["tag"], bound["value"],
                f"SEC {filing.form} {filing.accession} shows {bound['tag']} as 'Interest income' alone")


def _report(detail: dict, tag: str, value, note: str) -> None:
    detail.update(value=value, tag=tag, operating=False, upper_bound=None,
                  status="reported_zero" if value == 0 else "reported")
    detail["notes"].append(note)
