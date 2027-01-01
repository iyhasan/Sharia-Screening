"""Facts from a filing's own XBRL instance, dimensions included.

companyfacts (SecXbrlSource) drops every fact that carries a dimension, such as the
per-class cover-page share counts of dual-class issuers or revenue by segment.
"""
from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

from sharia_screener.datasources.cover_page import listings
from sharia_screener.datasources.joint_filings import COVER_SHARES, ENTITY_AXIS, own_facts
from sharia_screener.datasources.predecessors import predecessor_of
from sharia_screener.datasources.sec_xbrl_source import ANNUAL_FORMS, FOREIGN_ANNUAL_FORMS, SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

PERIOD_FORMS = {"10-K", "10-KT", "10-Q"}
# A 20-F filer may still file 10-Qs (JBS).
FOREIGN_INTERIM_FORMS = {"6-K", "6-K/A", "10-Q", "10-Q/A"}
_XBRLI = "{http://www.xbrl.org/2003/instance}"
_XBRLDI = "{http://xbrl.org/2006/xbrldi}"
_XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"


@dataclass(frozen=True)
class Fact:
    concept: str  # prefixed, e.g. "dei:EntityCommonStockSharesOutstanding"
    value: Decimal
    unit: str  # the measure's local name, e.g. "USD" or "shares"
    start: Optional[str]  # None for an instant
    end: str
    dimensions: tuple  # ((axis, member), ...), both prefixed

    def dims(self) -> dict:
        return dict(self.dimensions)


@dataclass(frozen=True)
class Filing:
    cik: str
    accession: str
    form: str
    report_date: str
    instance_url: str
    facts: tuple
    listings: tuple = ()  # the cover page's registered securities (depositary_receipts.py)


def parse_instance(xml_text: str) -> list[Fact]:
    prefixes = {}
    root = None
    for event, item in ET.iterparse(io.StringIO(xml_text), events=("start-ns", "start")):
        if event == "start-ns":
            prefix, uri = item
            prefixes.setdefault(uri, prefix)
        elif root is None:
            root = item
    if root is None:
        raise UpstreamDataError("SEC XBRL instance is empty")

    contexts = {}
    for ctx in root.iter(_XBRLI + "context"):
        period = ctx.find(_XBRLI + "period")
        instant = period.findtext(_XBRLI + "instant")
        start = None if instant else period.findtext(_XBRLI + "startDate")
        end = (instant or period.findtext(_XBRLI + "endDate") or "").strip()
        dims = []
        for member in ctx.iter():
            if member.tag == _XBRLDI + "explicitMember":
                dims.append((member.get("dimension"), (member.text or "").strip()))
            elif member.tag == _XBRLDI + "typedMember":
                typed = next(iter(member), None)
                value = (typed.text or "").strip() if typed is not None else ""
                dims.append((member.get("dimension"), value))
        contexts[ctx.get("id")] = (start.strip() if start else None, end, tuple(sorted(dims)))

    # unitRef names a unit by a filer-chosen id ("shares", "U_shares"); compare by its measure.
    measures = {}
    for unit in root.iter(_XBRLI + "unit"):
        measure = unit.findtext(_XBRLI + "measure")
        if measure:
            measures[unit.get("id")] = measure.strip().split(":")[-1]

    facts = []
    for elem in root:
        unit, ctx_id = elem.get("unitRef"), elem.get("contextRef")
        # Only numeric facts carry a unit; text blocks and nil values are not figures.
        if not unit or ctx_id not in contexts or elem.get(_XSI_NIL) == "true":
            continue
        try:
            value = Decimal((elem.text or "").strip())
        except InvalidOperation:
            continue
        uri, local = elem.tag[1:].split("}", 1)
        start, end, dims = contexts[ctx_id]
        facts.append(Fact(f"{prefixes.get(uri, uri)}:{local}", value, measures.get(unit, unit), start, end, dims))
    return facts


class SecFilingSource:
    """Reads the latest annual report's XBRL instance through a SecXbrlSource's fetchers."""

    ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/"
    MAX_INTERIM_READS = 3
    MAX_ANNUAL_READS = 4  # amendments skipped before the original 10-K, newest first

    def __init__(self, sec: SecXbrlSource):
        self.sec = sec
        self._filings = {}
        self._interims = {}
        self._quarterlies = {}

    def latest_annual_filing(self, ticker: str) -> Optional[Filing]:
        key = ticker.upper()
        if key not in self._filings:
            self._filings[key] = self._load_latest_annual(key)
        return self._filings[key]

    def _load_latest_annual(self, ticker: str) -> Optional[Filing]:
        for cik in self._ciks(ticker):
            filing = self._latest_annual_of(cik)
            if filing is not None:
                return filing
        return None

    def _ciks(self, ticker: str) -> list:
        """The registrant's CIK, then that of the predecessor whose reports it took over."""
        cik = self.sec._get_cik(ticker)
        if not cik:
            return []
        link = predecessor_of(cik)
        return [cik, link.cik] if link else [cik]

    def _latest_annual_of(self, cik: str) -> Optional[Filing]:
        recent = (
            self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik))
            .get("filings", {}).get("recent", {})
        )
        rows = zip(recent.get("form", []), recent.get("accessionNumber", []), recent.get("reportDate", []))
        for form, accession, report_date in [r for r in rows if r[0] in ANNUAL_FORMS][: self.MAX_ANNUAL_READS]:
            filing = self._load(cik, form, accession, report_date or "")
            # An amendment is often Part III only (directors, pay) with cover facts but no
            # statements; reading it would hide the original 10-K's balance sheet.
            if form.endswith("/A") and (filing is None or not _has_statements(filing)):
                continue
            return filing
        return None

    def latest_filing(self, ticker: str) -> Optional[Filing]:
        """The latest annual report, or the latest 10-Q of a company that has not filed one yet."""
        annual = self.latest_annual_filing(ticker)
        if annual is not None:
            return annual
        key = ticker.upper()
        if key not in self._quarterlies:
            cik = self.sec._get_cik(key)
            recent = {} if not cik else (
                self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {}))
            rows = list(zip(recent.get("form", []), recent.get("accessionNumber", []), recent.get("reportDate", [])))
            newest = max((r for r in rows if r[0] == "10-Q"), key=lambda r: r[2], default=None)
            if newest is None or any(form in ANNUAL_FORMS for form, _, _ in rows):
                self._quarterlies[key] = None
            else:
                self._quarterlies[key] = self._load(cik, *newest)
        return self._quarterlies[key]

    def foreign_interims(self, ticker: str, after: str) -> list[Filing]:
        """A foreign company's interim reports with XBRL for periods ending after a date, newest first."""
        key = (ticker.upper(), after)
        if key not in self._interims:
            cik = self.sec._get_cik(ticker)
            recent = (
                self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik))
                .get("filings", {}).get("recent", {})
            )
            rows = zip(*(recent.get(name, []) for name in
                         ("reportDate", "filingDate", "form", "accessionNumber", "isXBRL")))
            # Most 6-Ks are press releases without XBRL.
            newest = sorted((r for r in rows if r[2] in FOREIGN_INTERIM_FORMS and r[4] and r[0] > after), reverse=True)
            read = (self._load(cik, form, accession, period)
                    for period, _, form, accession, _ in newest[: self.MAX_INTERIM_READS])
            self._interims[key] = [filing for filing in read if filing]
        return self._interims[key]

    def calculation_linkbases(self, filing: Filing) -> list[str]:
        base = filing.instance_url.rsplit("/", 1)[0] + "/"
        names = [item.get("name", "") for item in self.sec._fetch_json(base + "index.json")
                 .get("directory", {}).get("item", [])]
        # Some filers put every linkbase inside their schema file instead.
        found = [n for n in names if n.endswith("_cal.xml")] or [n for n in names if n.endswith(".xsd")]
        return [self.sec._fetch_text(base + n) for n in found]

    def filing_date(self, ticker: str, accession: str) -> Optional[date]:
        recent = (
            self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=self.sec._get_cik(ticker)))
            .get("filings", {}).get("recent", {})
        )
        filed = dict(zip(recent.get("accessionNumber", []), recent.get("filingDate", []))).get(accession)
        return date.fromisoformat(filed) if filed else None

    def filing_for_period(self, ticker: str, report_date: str) -> tuple[Optional[Filing], Optional[str]]:
        """The original 10-K or 10-Q for the period ending report_date, and its filing date."""
        for cik in self._ciks(ticker):
            filing, filed = self._filing_of(cik, report_date)
            if filed is not None:
                return filing, filed
        return None, None

    def filing_before(self, ticker: str, day: date) -> tuple[Optional[Filing], Optional[str]]:
        """The last original 10-K or 10-Q filed on or before a day, and its filing date."""
        cik = self.sec._get_cik(ticker)
        recent = (
            self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik))
            .get("filings", {}).get("recent", {})
        )
        rows = zip(recent.get("filingDate", []), recent.get("form", []),
                   recent.get("accessionNumber", []), recent.get("reportDate", []))
        last = max((r for r in rows if r[1] in PERIOD_FORMS and r[0] <= day.isoformat()), default=None)
        return (None, None) if last is None else (self._load(cik, *last[1:]), last[0])

    def _filing_of(self, cik: str, report_date: str) -> tuple[Optional[Filing], Optional[str]]:
        recent = (
            self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik))
            .get("filings", {}).get("recent", {})
        )
        rows = zip(recent.get("form", []), recent.get("accessionNumber", []),
                   recent.get("reportDate", []), recent.get("filingDate", []))
        for form, accession, period, filed in rows:
            if form in PERIOD_FORMS and period == report_date:
                return self._load(cik, form, accession, period), filed
        return None, None

    def _load(self, cik: str, form: str, accession: str, report_date: str) -> Optional[Filing]:
        base = self.ARCHIVE_URL.format(cik=int(cik), accession=accession.replace("-", ""))
        name = self._instance_name(self.sec._fetch_json(base + "index.json"))
        if name is None:
            return None
        url = base + name
        try:
            text = self.sec._fetch_text(url)
            facts = own_facts(parse_instance(text), text, cik, report_date)
        except ET.ParseError as exc:
            raise UpstreamDataError(f"SEC XBRL instance could not be parsed: {url}") from exc
        return Filing(cik, accession, form, report_date, url, tuple(facts), listings(text))

    @staticmethod
    def _instance_name(index: dict) -> Optional[str]:
        names = [item.get("name", "") for item in index.get("directory", {}).get("item", [])]
        # Inline XBRL filings carry SEC's extracted instance as <primary>_htm.xml;
        # older filings carry the instance itself beside its linkbases.
        extracted = [n for n in names if n.endswith("_htm.xml")]
        if extracted:
            return extracted[0] if len(extracted) == 1 else None
        linkbases = ("_cal.xml", "_def.xml", "_lab.xml", "_pre.xml", "FilingSummary.xml")
        plain = [n for n in names if n.endswith(".xml") and not n.endswith(linkbases)]
        return plain[0] if len(plain) == 1 else None


def _has_statements(filing: Filing) -> bool:
    # A balance sheet shows as numeric instants at the report date outside the cover (dei) facts.
    if not any(f.concept == COVER_SHARES for f in filing.facts):
        return False
    shown = {f.concept.split(":")[-1] for f in filing.facts
             if not f.concept.startswith("dei:") and f.start is None and f.end == filing.report_date}
    # A foreign amendment may repeat a few figures, total assets among them, without the statements (Ferrovial's 20-F/A).
    if filing.form in FOREIGN_ANNUAL_FORMS:
        return "Assets" in shown and bool(shown & {"EquityAndLiabilities", "LiabilitiesAndStockholdersEquity"})
    return bool(shown)


CLASS_AXIS = "us-gaap:StatementClassOfStockAxis"
AVERAGE_SHARES = "us-gaap:WeightedAverageNumberOfSharesOutstandingBasic"
AVERAGE_TOLERANCE = Decimal("0.10")
ROUNDING_LIMIT = Decimal("0.001")
BALANCE_SHEET_SHARES = "us-gaap:CommonStockSharesOutstanding"


@dataclass(frozen=True)
class ShareCount:
    total: Optional[Decimal]
    as_of: Optional[str]
    classes: tuple  # ((member, count), ...); empty when the filing reports one undimensioned total
    problem: Optional[str] = None  # why there is no total


def _per_class(facts: list) -> tuple[dict, Optional[str]]:
    counts = {}
    for fact in facts:
        if len(fact.dimensions) != 1 or fact.dimensions[0][0] != CLASS_AXIS:
            return {}, f"a count carries other dimensions: {fact.dimensions}"
        member = fact.dimensions[0][1]
        if counts.setdefault(member, fact.value) != fact.value:
            return {}, f"differing counts for {member}"
    return counts, None


def _is_rounded(a: Decimal, b: Decimal) -> bool:
    """Whether one count is the other rounded, and close enough that no share class fits in between."""
    exact, rounded = sorted((a, b), key=lambda v: v.normalize().as_tuple().exponent)
    unit = Decimal(1).scaleb(rounded.normalize().as_tuple().exponent)
    return abs(exact - rounded) <= min(unit / 2, rounded * ROUNDING_LIMIT)


def _class_only(facts: list) -> list:
    return [f for f in facts if len(f.dimensions) == 1 and f.dimensions[0][0] == CLASS_AXIS]


def balance_sheet_classes(filing: Filing, not_classes=frozenset()) -> tuple[dict, Optional[str]]:
    """Per-class shares outstanding on the latest balance sheet, or none with the reason.

    Facts on other axes (the equity statement's StatementEquityComponentsAxis) are not
    class counts. `not_classes` names members that are totals, such as Berkshire's
    equivalent Class A shares, and a class with no shares out is left out. Where the balance
    sheet also gives an undimensioned total, the classes must add up to it, so a class it
    leaves out is caught. A single class may be that total rounded (International Paper).
    """
    balance = [f for f in filing.facts if f.concept == BALANCE_SHEET_SHARES and f.start is None]
    per_class = [f for f in _class_only(balance) if f.dimensions[0][1] not in not_classes]
    latest = max((f.end for f in per_class), default=None)
    counts, problem = _per_class([f for f in per_class if f.end == latest])
    if problem:
        return {}, problem
    counts = {member: value for member, value in counts.items() if value}
    if not counts:
        return {}, None
    totals = {f.value for f in balance if not f.dimensions and f.end == latest}
    total = sum(counts.values(), Decimal("0"))
    if len(counts) == 1 and len(totals) == 1 and _is_rounded(total, *totals):
        return counts, None
    if totals and totals != {total}:
        return {}, f"the balance-sheet classes do not add up to its total on {latest}"
    return counts, None


def _without_subsidiaries(filing: Filing, cover: list) -> list:
    """The cover-page counts less those of subsidiaries that file in the same report (Duke Energy Ohio).

    They are left out only when the average shares behind the company's own earnings per share
    confirm the count that names no company: it must not be a part of a group listed twice.
    That count may name the company's one share class (Cinemark).
    """
    own = [f for f in cover if not any(axis == ENTITY_AXIS for axis, _ in f.dimensions)]
    counts = {f.value for f in own if not f.dimensions} or {f.value for f in own}
    average = [f.value for f in filing.facts
               if f.concept == AVERAGE_SHARES and not f.dimensions and _is_fiscal_year(f, filing.report_date)]
    if len(counts) != 1 or not average:
        return cover
    count = next(iter(counts))
    return own if all(abs(count - a) <= a * AVERAGE_TOLERANCE for a in average) else cover


def _is_whole_balance(filing: Filing, count: Decimal) -> bool:
    """Whether one class's cover-page count is all the shares on a balance sheet that names no class."""
    totals = {f.value for f in filing.facts if f.concept == BALANCE_SHEET_SHARES and f.start is None
              and not f.dimensions and f.end == filing.report_date}
    return len(totals) == 1 and all(abs(count - total) <= total * ROUNDING_LIMIT for total in totals)


def cover_share_count(filing: Filing, not_classes=frozenset(), all_classes=frozenset()) -> ShareCount:
    """All classes' cover-page shares outstanding, or no total with the reason.

    Per-class counts are used only when every class the balance sheet reports shares
    outstanding for also has a cover-page count, so a sum is never partial. An
    undimensioned count beside per-class counts is accepted only as their sum: a filer
    may tag one class without a dimension and the others with one. `all_classes` names the
    classes where the filing's earnings per share already show the cover page lists them all.
    """
    def fail(problem):
        return ShareCount(None, None, (), problem)

    cover = [f for f in filing.facts if f.concept == COVER_SHARES and f.unit == "shares" and f.start is None]
    if not cover:
        return fail("no cover-page share count")
    cover = _without_subsidiaries(filing, cover)
    dates = {f.end for f in cover}
    if len(dates) > 1:
        return fail(f"cover-page counts are dated differently: {sorted(dates)}")
    as_of = dates.pop()

    totals = {f.value for f in cover if not f.dimensions}
    if len(totals) > 1:
        return fail("differing undimensioned cover-page counts")
    dimensioned = [f for f in cover if f.dimensions and f.dims().get(CLASS_AXIS) not in not_classes]
    if not dimensioned:
        return ShareCount(totals.pop(), as_of, ())

    counts, problem = _per_class(dimensioned)
    if problem:
        return fail(problem)
    total = sum(counts.values(), Decimal("0"))
    if totals and totals != {total}:
        return fail(f"the undimensioned cover-page count {totals.pop()} is not the sum of the per-class counts {total}")

    expected, problem = balance_sheet_classes(filing, not_classes)
    if set(counts) == set(all_classes):
        expected, problem = counts, None
    if len(counts) == 1 and not expected and not problem and _is_whole_balance(filing, total):
        return ShareCount(total, as_of, ())  # one class is all the shares, so it needs no weight
    if problem or not expected:
        return fail(problem or "no per-class balance-sheet count to check the classes against")
    missing = sorted(set(expected) - set(counts))
    if missing:
        return fail(f"no cover-page count for {', '.join(missing)}")
    return ShareCount(total, as_of, tuple(sorted(counts.items())))


SEGMENT_AXES = {"us-gaap:StatementBusinessSegmentsAxis", "srt:ProductOrServiceAxis", "us-gaap:ProductOrServiceAxis",
                "ifrs-full:SegmentsAxis", "ifrs-full:ProductsAndServicesAxis"}
REVENUE_CONCEPTS = {
    "us-gaap:Revenues", "us-gaap:SalesRevenueNet",
    "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
    "us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax",
    "ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers", "ifrs-full:RevenueFromSaleOfGoods",
}
# Cash, securities and debt lines, for the deposit and debt features that will read them.
BALANCE_SHEET_CONCEPTS = {f"us-gaap:{name}" for name in (
    "Cash", "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments",
    "CashAndCashEquivalentsFairValueDisclosure", "RestrictedCashAndCashEquivalentsAtCarryingValue",
    "ShortTermInvestments", "OtherShortTermInvestments", "MarketableSecuritiesCurrent",
    "MarketableSecuritiesNoncurrent", "AvailableForSaleSecuritiesDebtSecurities",
    "AvailableForSaleSecuritiesDebtSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent",
    "HeldToMaturitySecurities", "EquitySecuritiesFvNi", "LongTermInvestments", "OtherLongTermInvestments",
    "LongTermDebt", "LongTermDebtCurrent", "LongTermDebtNoncurrent", "DebtCurrent", "ShortTermBorrowings",
    "CommercialPaper", "DebtInstrumentCarryingAmount", "OtherLongTermDebt", "UnsecuredDebt",
    "DebtLongtermAndShorttermCombinedAmount", "LineOfCredit", "FinanceLeaseLiability",
    "FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent",
)}
READ_CONCEPTS = {COVER_SHARES, BALANCE_SHEET_SHARES} | REVENUE_CONCEPTS | BALANCE_SHEET_CONCEPTS


def _is_fiscal_year(fact: Fact, end: str) -> bool:
    if fact.start is None or fact.end != end:
        return False
    # 52/53-week fiscal years run 364 or 371 days.
    return 350 <= (date.fromisoformat(fact.end) - date.fromisoformat(fact.start)).days <= 380


def segment_revenue(filing: Filing) -> list[Fact]:
    """Revenue for the reported fiscal year on a segment or product/service axis, with every dimension it carries."""
    return [
        f for f in filing.facts
        if f.concept in REVENUE_CONCEPTS
        and any(axis in SEGMENT_AXES for axis, _ in f.dimensions)
        and _is_fiscal_year(f, filing.report_date)
    ]


# A segment total before eliminations carries this beside its segment axis.
_OPERATING_SEGMENTS = {("srt:ConsolidationItemsAxis", "us-gaap:OperatingSegmentsMember"),
                       ("ifrs-full:SegmentConsolidationItemsAxis", "ifrs-full:OperatingSegmentsMember")}


def revenue_by_axis(filing: Filing, start: Optional[str] = None) -> tuple[set, dict]:
    """The fiscal year's total revenue figures, and each member's revenue per segment or product axis.

    A fact counts only when that axis is its one dimension (beside OperatingSegmentsMember),
    so a product-by-segment or geographic split is never added in. For a 10-Q, `start` names
    the year to date instead. A member reported
    under several revenue concepts, or before and after eliminations, keeps the largest.
    """
    totals, axes = set(), {}
    for fact in filing.facts:
        read = ((fact.start, fact.end) == (start, filing.report_date) if start and filing.form not in ANNUAL_FORMS
                else _is_fiscal_year(fact, filing.report_date))
        if fact.concept not in REVENUE_CONCEPTS or not read:
            continue
        dims = [d for d in fact.dimensions if d not in _OPERATING_SEGMENTS]
        if not fact.dimensions:
            totals.add(fact.value)
        elif len(dims) == 1 and dims[0][0] in SEGMENT_AXES:
            axis, member = dims[0]
            members = axes.setdefault(axis, {})
            members[member] = max(fact.value, members.get(member, fact.value))
    return totals, axes


def balance_sheet_components(filing: Filing) -> list[Fact]:
    """Cash, securities and debt facts at the report date, dimensioned or not."""
    return [
        f for f in filing.facts
        if f.concept in BALANCE_SHEET_CONCEPTS and f.start is None and f.end == filing.report_date
    ]
