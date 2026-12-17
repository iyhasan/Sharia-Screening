"""SecFilingSource on inline XBRL snippets and the recorded AAPL, GHC and GOOGL filings."""
from dataclasses import replace
from decimal import Decimal

import pytest

from recorded import patch_network
from sharia_screener.datasources.sec_filing_source import (
    COVER_SHARES,
    SecFilingSource,
    balance_sheet_components,
    cover_share_count,
    parse_instance,
    segment_revenue,
)
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

SNIPPET = """<?xml version="1.0" encoding="utf-8"?>
<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
  xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
  xmlns:dei="http://xbrl.sec.gov/dei/2025" xmlns:gaap="http://fasb.org/us-gaap/2025">
  <context id="fy"><entity><identifier scheme="x">1</identifier></entity>
    <period><startDate>2025-01-01</startDate><endDate>2025-12-31</endDate></period></context>
  <context id="a"><entity><identifier scheme="x">1</identifier><segment>
    <xbrldi:explicitMember dimension="us-gaap:StatementClassOfStockAxis">us-gaap:CommonClassAMember</xbrldi:explicitMember>
    <xbrldi:typedMember dimension="x:TrancheAxis"><x:t xmlns:x="urn:x">7</x:t></xbrldi:typedMember>
  </segment></entity><period><instant>2026-02-20</instant></period></context>
  <unit id="usd"><measure>iso4217:USD</measure></unit>
  <gaap:Revenues contextRef="fy" unitRef="usd" decimals="-3">-1500.5</gaap:Revenues>
  <dei:EntityCommonStockSharesOutstanding contextRef="a" unitRef="shares">12</dei:EntityCommonStockSharesOutstanding>
  <gaap:Assets contextRef="fy" unitRef="usd" xsi:nil="true"/>
  <dei:DocumentType contextRef="fy">10-K</dei:DocumentType>
</xbrl>"""


def test_parse_keeps_numeric_facts_with_prefix_period_and_dimensions():
    revenue, shares = parse_instance(SNIPPET)
    # The concept takes the prefix the filing declares, not a fixed one.
    assert (revenue.concept, revenue.value, revenue.unit) == ("gaap:Revenues", Decimal("-1500.5"), "USD")
    assert (revenue.start, revenue.end, revenue.dimensions) == ("2025-01-01", "2025-12-31", ())
    assert shares.unit == "shares"  # no unit element for this id: the id stands in
    assert shares.concept == COVER_SHARES and shares.start is None and shares.end == "2026-02-20"
    assert shares.dims() == {"us-gaap:StatementClassOfStockAxis": "us-gaap:CommonClassAMember", "x:TrancheAxis": "7"}


def test_a_unit_is_read_by_its_measure_not_its_id():
    # Berkshire's 10-K names the shares unit "U_shares"; its cover counts were missed by id.
    xml = SNIPPET.replace('unitRef="shares"', 'unitRef="U_shares"').replace(
        "</unit>", '</unit><unit id="U_shares"><measure>xbrli:shares</measure></unit>'
    )
    assert parse_instance(xml)[1].unit == "shares"


@pytest.fixture
def filings(monkeypatch):
    patch_network(monkeypatch)
    source = SecFilingSource(SecXbrlSource(user_agent="sharia-screener tests"))
    return source.latest_annual_filing


def test_latest_annual_filing_names_its_accession_and_instance(filings):
    filing = filings("GHC")
    assert (filing.form, filing.accession, filing.report_date) == ("10-K", "0001628280-26-011405", "2025-12-31")
    assert filing.instance_url == (
        "https://www.sec.gov/Archives/edgar/data/104889/000162828026011405/ghc-20251231_htm.xml"
    )


@pytest.mark.parametrize("ticker, total, as_of, classes", [
    ("GHC", "4361835", "2026-02-20",
     {"us-gaap:CommonClassAMember": "964001", "us-gaap:CommonClassBMember": "3397834"}),
    ("GOOGL", "12097000000", "2026-01-28",
     {"us-gaap:CommonClassAMember": "5822000000", "us-gaap:CommonClassBMember": "837000000",
      "goog:CapitalClassCMember": "5438000000"}),
])
def test_dual_class_counts_are_summed_over_every_class(filings, ticker, total, as_of, classes):
    count = cover_share_count(filings(ticker))
    assert count.problem is None
    assert (count.total, count.as_of) == (Decimal(total), as_of)
    assert dict(count.classes) == {k: Decimal(v) for k, v in classes.items()}


def test_single_class_filer_reports_one_undimensioned_total(filings):
    count = cover_share_count(filings("AAPL"))
    assert (count.total, count.as_of, count.classes) == (Decimal("14532182000"), "2026-10-23", ())


def _without(filing, member):
    facts = [f for f in filing.facts if not (f.concept == COVER_SHARES and f.dims().get(
        "us-gaap:StatementClassOfStockAxis") == member)]
    return replace(filing, facts=tuple(facts))


def test_a_class_missing_from_the_cover_page_gives_no_partial_sum(filings):
    count = cover_share_count(_without(filings("GOOGL"), "us-gaap:CommonClassBMember"))
    assert count.total is None
    assert count.problem == "no cover-page count for us-gaap:CommonClassBMember"


def test_cover_counts_on_different_dates_give_no_sum(filings):
    filing = filings("GHC")
    facts = [replace(f, end="2026-01-01") if f.concept == COVER_SHARES and "ClassB" in str(f.dimensions) else f
             for f in filing.facts]
    count = cover_share_count(replace(filing, facts=tuple(facts)))
    assert count.total is None and count.problem.startswith("cover-page counts are dated differently")


def test_a_count_on_another_axis_gives_no_sum(filings):
    filing = filings("GHC")
    facts = [replace(f, dimensions=f.dimensions + (("dei:LegalEntityAxis", "x:SubMember"),))
             if f.concept == COVER_SHARES and "ClassA" in str(f.dimensions) else f for f in filing.facts]
    count = cover_share_count(replace(filing, facts=tuple(facts)))
    assert count.total is None and count.problem.startswith("a count carries other dimensions")


def test_segment_revenue_carries_axis_and_member(filings):
    by_member = {
        f.dims().get("srt:ProductOrServiceAxis"): f.value
        for f in segment_revenue(filings("GOOGL"))
        if f.dims().get("us-gaap:StatementBusinessSegmentsAxis") == "goog:GoogleServicesMember"
    }
    assert by_member["goog:YouTubeAdvertisingRevenueMember"] == Decimal("40367000000")
    assert all(f.start == "2025-01-01" and f.end == "2025-12-31" for f in segment_revenue(filings("GOOGL")))


def test_balance_sheet_components_are_read_at_the_report_date(filings):
    facts = {(f.concept, f.dimensions): f.value for f in balance_sheet_components(filings("AAPL"))}
    assert facts[("us-gaap:MarketableSecuritiesCurrent", ())] == Decimal("20417000000")
    assert facts[("us-gaap:CommercialPaper", ())] == Decimal("1997000000")


def _instance(cover=True, balance_sheet=True):
    facts = []
    if cover:
        facts.append('<dei:EntityCommonStockSharesOutstanding contextRef="c" unitRef="sh">100'
                     '</dei:EntityCommonStockSharesOutstanding>')
    if balance_sheet:
        facts.append('<gaap:Assets contextRef="bs" unitRef="usd">5000</gaap:Assets>')
    return f"""<xbrl xmlns="http://www.xbrl.org/2003/instance"
  xmlns:dei="http://xbrl.sec.gov/dei/2025" xmlns:gaap="http://fasb.org/us-gaap/2025">
  <context id="c"><entity><identifier scheme="x">1</identifier></entity><period><instant>2026-02-20</instant></period></context>
  <context id="bs"><entity><identifier scheme="x">1</identifier></entity><period><instant>2025-12-31</instant></period></context>
  <unit id="sh"><measure>xbrli:shares</measure></unit><unit id="usd"><measure>iso4217:USD</measure></unit>
  {''.join(facts)}</xbrl>"""


class _Sec:
    """The SecXbrlSource fetchers SecFilingSource uses, over one filer's listed filings."""

    def __init__(self, filings):
        self.filings = filings  # [(form, accession, instance xml or None)], newest first

    def _get_cik(self, ticker):
        return "0000000001"

    def _fetch_json(self, url):
        if url == SecXbrlSource.SUBMISSIONS_URL.format(cik="0000000001"):
            forms, accessions, _ = zip(*self.filings)
            return {"filings": {"recent": {"form": list(forms), "accessionNumber": list(accessions),
                                           "reportDate": ["2025-12-31"] * len(forms)}}}
        accession = url.split("/")[-2]
        xml = next(x for _, a, x in self.filings if a.replace("-", "") == accession)
        return {"directory": {"item": [{"name": "x_htm.xml"}] if xml else []}}

    def _fetch_text(self, url):
        return next(x for _, a, x in self.filings if a.replace("-", "") in url)


@pytest.mark.parametrize("amendment", [
    _instance(balance_sheet=False),  # Part III only: cover facts, no statements
    _instance(cover=False),
    None,  # no XBRL instance at all
])
def test_an_amendment_without_statements_is_skipped_for_the_original(amendment):
    sec = _Sec([("10-K/A", "0000000001-26-000002", amendment), ("10-K", "0000000001-26-000001", _instance())])
    filing = SecFilingSource(sec).latest_annual_filing("X")
    assert (filing.form, filing.accession) == ("10-K", "0000000001-26-000001")


def test_a_full_amendment_is_read():
    sec = _Sec([("10-K/A", "0000000001-26-000002", _instance()), ("10-K", "0000000001-26-000001", _instance())])
    assert SecFilingSource(sec).latest_annual_filing("X").form == "10-K/A"
