"""A successor registrant's annual figures come from its predecessor only on filed evidence."""
import json
from decimal import Decimal

import pytest

from sharia_screener.datasources.predecessors import DATA, predecessor_of
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

XOM, OLD = "0002115436", "0000034088"
YEAR = {"start": "2025-01-01", "end": "2025-12-31", "form": "10-K", "fp": "FY", "filed": "2026-02-18"}


def usd(*entries):
    return {"units": {"USD": list(entries)}}


def at(end, val, form, filed):
    return {"end": end, "val": val, "form": form, "fp": "FY" if form == "10-K" else "Q3", "filed": filed}


def successor(year_end_assets=448980):
    return {"facts": {"us-gaap": {"Assets": usd(
        at("2025-12-31", year_end_assets, "10-Q", "2026-11-02"), at("2026-09-30", 470917, "10-Q", "2026-11-02"))}}}


OLD_FACTS = {"facts": {"us-gaap": {
    "Assets": usd(at("2025-12-31", 448980, "10-K", "2026-02-18"), at("2026-09-30", 1, "10-Q", "2026-11-05")),
    "Revenues": usd({**YEAR, "val": 332238}),
}}}


def source(facts, tickers=None):
    sec = SecXbrlSource(user_agent="sharia-screener tests")
    sec._ticker_map = tickers or {"XOM": XOM}
    urls = {SecXbrlSource.FACTS_URL.format(cik=c): p for c, p in facts.items()}
    sec._fetch_json = lambda url: urls[url] if url in urls else {}  # no list of filings: nothing newer than the feed
    return sec


def test_every_link_cites_the_successors_own_filing():
    for cik, entry in json.loads(DATA.read_text())["successors"].items():
        assert len(cik) == len(entry["predecessor"]) == 10
        assert "8-K12" in entry["source"] and "12g-3" in entry["source"] and entry["accession"]


def test_annual_income_comes_from_the_predecessor_and_the_balance_sheet_from_the_successor():
    fin = source({XOM: successor(), OLD: OLD_FACTS}).get_financials("XOM")
    assert (fin["total_income"], fin["income_period_end"]) == (Decimal("332238"), "2025-12-31")
    # What the predecessor filed after the reorganisation is another entity's balance sheet.
    assert (fin["total_assets"], fin["balance_sheet_date"]) == (Decimal("470917"), "2026-09-30")
    assert "predecessor registrant Exxon Mobil Corporation (CIK 34088)" in fin["filer_notes"][0]


def test_a_different_year_end_balance_sheet_is_not_the_same_business():
    fin = source({XOM: successor(year_end_assets=448979), OLD: OLD_FACTS}).get_financials("XOM")
    assert fin["total_income"] is None
    assert "are not used" in fin["filer_notes"][0]


def test_a_registrant_with_no_cited_link_stays_without_annual_income():
    # HONA was spun off in 2026 and has no 10-K; its former parent's figures are not its own.
    hona = "0002089271"
    assert predecessor_of(hona) is None
    assert source({hona: successor()}, {"HONA": hona}).get_financials("HONA")["total_income"] is None


@pytest.mark.parametrize("new_form,read_from", [("10-Q", OLD), ("10-K", XOM)])
def test_the_annual_filing_is_the_predecessors_until_the_successor_files_one(new_form, read_from):
    sec = source({})
    listing = {XOM: new_form, OLD: "10-K"}
    sec._fetch_json = lambda url: {"filings": {"recent": {
        "form": [listing[url[-15:-5]]], "accessionNumber": ["x"], "reportDate": ["2025-12-31"],
        "filingDate": ["2026-02-18"]}}}
    filings = SecFilingSource(sec)
    filings._load = lambda cik, *rest: cik
    assert filings.latest_annual_filing("XOM") == read_from
    assert filings.filing_for_period("XOM", "2025-12-31")[0] == XOM
