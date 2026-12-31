"""companyfacts that runs behind the filings (datasources/newest_reports.py)."""
from decimal import Decimal as D

import pytest

from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

CIK = "0000000001"
BASE = "https://www.sec.gov/Archives/edgar/data/1/19/"
INSTANCE = """<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:us-gaap="u" xmlns:iso4217="i" xmlns:xbrldi="http://xbrl.org/2006/xbrldi">
<context id="now"><entity><identifier scheme="s">1</identifier></entity><period><instant>2026-09-30</instant></period></context>
<context id="sub"><entity><identifier scheme="s">1</identifier><segment><xbrldi:explicitMember dimension="dei:LegalEntityAxis">x:Sub</xbrldi:explicitMember></segment></entity><period><instant>2026-09-30</instant></period></context>
<unit id="usd"><measure>iso4217:USD</measure></unit>
<us-gaap:Assets contextRef="now" unitRef="usd" decimals="0">900</us-gaap:Assets>
<us-gaap:Assets contextRef="sub" unitRef="usd" decimals="0">400</us-gaap:Assets>
<us-gaap:LongTermDebt contextRef="now" unitRef="usd" decimals="0">{debt}</us-gaap:LongTermDebt>
</xbrl>"""


def source(form="10-Q", period="2026-09-30", debt="300"):
    sec = SecXbrlSource("test")
    sec._ticker_map = {"LAG": CIK}
    sec.read = []

    def entry(value, end, start=None):
        return {"units": {"USD": [{"start": start, "end": end, "val": value, "form": "10-Q", "fp": "Q2", "filed": "2026-08-01"}]}}
    answers = {
        sec.FACTS_URL.format(cik=CIK): {"cik": 1, "facts": {"us-gaap": {"Assets": entry(800, "2026-06-30"), "LongTermDebt": entry(200, "2026-06-30")}}},
        sec.SUBMISSIONS_URL.format(cik=CIK): {"filings": {"recent": {
            "form": [form], "accessionNumber": ["1-9"], "reportDate": [period], "filingDate": ["2026-11-05"]}}},
        BASE + "index.json": {"directory": {"item": [{"name": "a_htm.xml"}]}},
    }
    sec._fetch_json = lambda url: sec.read.append(url) or answers[url]
    sec._fetch_text = lambda url: INSTANCE.replace("{debt}", debt)
    return sec


def test_the_newest_report_is_read_when_the_feed_lacks_it():
    found = source().get_financials("LAG")
    assert (found["balance_sheet_date"], found["total_assets"], found["interest_bearing_debt"]) == ("2026-09-30", D("900"), D("300"))
    assert "10-Q 1-9 for 2026-09-30" in found["filer_notes"][0] and "ends at 2026-06-30" in found["filer_notes"][0]


@pytest.mark.parametrize("form, period", [("10-Q", "2026-06-30"), ("8-K", "2026-09-30")])
def test_a_feed_that_is_up_to_date_is_used_alone(form, period):
    sec = source(form, period)
    assert sec.get_financials("LAG")["total_assets"] == 800
    assert BASE + "index.json" not in sec.read


def test_the_facts_are_downloaded_once_for_a_company():
    sec = source()
    first = sec.get_company_facts("LAG")
    assert sec.get_company_facts("LAG") is first and sec.read.count(sec.FACTS_URL.format(cik=CIK)) == 1


def test_a_report_between_the_feed_and_the_newest_is_read_too():
    sec = source()
    listing = sec._fetch_json(sec.SUBMISSIONS_URL.format(cik=CIK))["filings"]["recent"]
    for key, value in {"form": "10-Q", "accessionNumber": "1-8", "reportDate": "2026-08-31", "filingDate": "2026-10-01"}.items():
        listing[key].append(value)
    fetch = sec._fetch_json
    sec._fetch_json = lambda url: fetch(url.replace("/18/", "/19/"))
    notes = sec.get_company_facts("LAG")["filer_notes"]
    assert ["1-8" in notes[0], "1-9" in notes[1], len(notes)] == [True, True, 2]
