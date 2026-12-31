"""Figures companyfacts lacks, read from recorded filings; what must not be taken is tested beside each."""
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from sharia_screener.datasources import filed_figures, filing_gaps
from sharia_screener.datasources.filing_labels import parse_shown_labels
from sharia_screener.datasources.sec_filing_source import Filing, parse_instance
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

FIXTURES = Path(__file__).parent / "fixtures"
CIKS = {"GE": "0000040545", "GEV": "0001996810", "AEP": "0000004904", "URI": "0001067701", "VTR": "0000740260",
        "CVX": "0000093410", "TGT": "0000027419", "CMI": "0000026172", "MPWR": "0001280452", "IDXX": "0000874716",
        "COST": "0000909832"}
BALANCE = {"GE": "2026-09-30", "GEV": "2026-09-30", "AEP": "2026-03-31", "URI": "2026-09-30", "VTR": "2026-09-30",
           "CVX": "2026-09-30", "TGT": "2026-10-31"}
YEARS = {"CVX": ("2025-01-01", "2025-12-31"), "CMI": ("2025-01-01", "2025-12-31"),
         "MPWR": ("2025-01-01", "2025-12-31"), "IDXX": ("2025-01-01", "2025-12-31"),
         "COST": ("2025-09-01", "2026-08-30")}
M = 1000000


def recorded(ticker, period, accession):
    text = (FIXTURES / f"gap_{ticker.lower()}_{period}.xml").read_text()
    return Filing(CIKS[ticker], accession, "10-X", period, "https://sec/f_htm.xml", tuple(parse_instance(text)))


class Filings:
    """Serves one recorded filing for its period, as SecFilingSource does."""

    def __init__(self, filing, labels=None):
        self.filing, self.sec = filing, SecXbrlSource(user_agent="sharia-screener tests")
        self.sec._fetch_json = lambda url: {"directory": {"item": [{"name": "x_lab.xml"}] if labels else []}}
        self.sec._fetch_text = lambda url: (FIXTURES / f"gap_labels_{labels}.xml").read_text()

    def latest_annual_filing(self, ticker):
        return self.filing

    def filing_for_period(self, ticker, period):
        return (self.filing, "2026-11-01") if period == self.filing.report_date else (None, None)


def checked(ticker, figure):
    return filed_figures.entry_for(CIKS[ticker], figure)["accession"]


def balance(ticker, change=lambda f: f, **found):
    figure = "cash" if ticker in ("CVX", "TGT") else "property"
    filing = change(recorded(ticker, BALANCE[ticker], checked(ticker, figure)))
    fin = {"cik": CIKS[ticker], "balance_sheet_date": BALANCE[ticker], "tangible_assets": None,
           "cash_equivalents": None, "interest_income_detail": None, **found}
    return fin, filing_gaps.fill(ticker, fin, Filings(filing))


def income(ticker, accession=None, labels=None, bound=None, change=lambda f: f):
    start, end = YEARS[ticker]
    filing = change(recorded(ticker, end, accession or "0"))
    detail = {"status": "not_reported", "value": None, "tag": None, "operating": None, "upper_bound": bound, "notes": []}
    fin = {"cik": CIKS[ticker], "income_period_start": start, "income_period_end": end,
           "interest_income_detail": detail}
    return detail, filing_gaps.fill(ticker, fin, Filings(filing, labels))


def without(concept):
    return lambda filing: replace(filing, facts=tuple(f for f in filing.facts if f.concept != concept))


def test_every_entry_cites_a_filing_and_names_whole_tags():
    issuers = json.loads(filed_figures.DATA.read_text())["issuers"]
    kinds = {"property", "cash", "interest_income", "interest_income_upper_bound"}
    for cik, issuer in issuers.items():
        assert len(cik) == 10 and set(issuer["figures"]) <= kinds
        for entry in issuer["figures"].values():
            assert entry["add"] and entry["accession"] and entry["source"] and entry["checked"]
            assert all(":" in ref["concept"] for ref in entry["add"] + entry.get("subtract", []))


@pytest.mark.parametrize("ticker, tangible", [
    ("GE", (18237 - 11005 + 12743 + 1101) * M),  # gross less depreciation, inventory, operating leases once
    ("GEV", (15290 - 8277 + 13045 + 807) * M),
    ("AEP", (94854 + 650) * M),  # the parent's, not one of its seven registrant subsidiaries'
    ("URI", (18363 + 1154 + 313 + 1454) * M),
    # Without acquired lease intangibles; the operating leases inside the line count once.
    ("VTR", (27297476 - 2046823) * 1000),
])
def test_property_on_the_filers_own_line(ticker, tangible):
    fin, _ = balance(ticker)
    assert fin["tangible_assets"] == Decimal(tangible)
    assert any(checked(ticker, "property") in note for note in fin["tangible_assets_notes"])


@pytest.mark.parametrize("ticker, cash", [("CVX", 12804 * M), ("TGT", 4464 * M)])
def test_cash_on_the_filers_own_line(ticker, cash):
    fin, notes = balance(ticker)
    assert fin["cash_equivalents"] == Decimal(cash)
    assert (fin["interest_bearing_securities"], fin["securities_problem"]) == (Decimal("0"), None)
    assert checked(ticker, "cash") in notes[0]


def test_a_figure_companyfacts_gives_is_kept():
    fin, notes = balance("GE", tangible_assets=Decimal("5"))
    assert fin["tangible_assets"] == Decimal("5") and notes == []


@pytest.mark.parametrize("ticker, concept", [
    ("GE", "us-gaap:PropertyPlantAndEquipmentGross"),
    ("AEP", "aep:AccumulatedDepreciationDepletionAndAmortizationPropertyPlantAndEquipmentIncludingPublicUtilities"),
    ("VTR", "us-gaap:FiniteLivedIntangibleAssetsGross"),
    ("CVX", "us-gaap:RestrictedCashCurrent"),
    ("URI", "us-gaap:PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"),
])
def test_a_missing_part_or_check_leaves_the_figure_unknown(ticker, concept):
    fin, notes = balance(ticker, without(concept))
    assert fin["tangible_assets"] is None and fin["cash_equivalents"] is None
    assert "no figure for" in notes[0]


def test_a_check_that_does_not_add_up_leaves_the_figure_unknown():
    def restate(filing):
        return replace(filing, facts=tuple(
            replace(f, value=f.value - M) if f.concept == "us-gaap:RestrictedCashCurrent" else f for f in filing.facts))
    fin, notes = balance("CVX", restate)
    assert fin["cash_equivalents"] is None and "is not" in notes[0]


def test_a_subsidiarys_property_is_not_the_groups():
    def subsidiaries_only(filing):
        return replace(filing, facts=tuple(f for f in filing.facts if f.dimensions))
    assert balance("AEP", subsidiaries_only)[0]["tangible_assets"] is None


def test_another_balance_sheet_date_is_not_read():
    filing = recorded("GE", "2026-09-30", "x")
    entry = filed_figures.entry_for(CIKS["GE"], "property")
    with pytest.raises(filed_figures.NotFiled):
        filed_figures.read(filing, entry, None, "2026-06-30")


def test_chevrons_interest_income_is_all_in_its_all_other_segment():
    detail, _ = income("CVX", checked("CVX", "interest_income"))
    assert (detail["status"], detail["value"], detail["operating"]) == ("reported", Decimal(257 * M), False)
    assert detail["tag"] == "us-gaap:InvestmentIncomeInterest [AllOtherSegmentsMember]"
    assert checked("CVX", "interest_income") in detail["notes"][0]


def test_an_interest_entry_is_not_used_for_a_filing_it_was_not_read_in():
    detail, notes = income("CVX", "0000093410-27-000001")
    assert (detail["status"], detail["value"]) == ("not_reported", None)
    assert "not used until it is checked" in notes[0]


@pytest.mark.parametrize("ticker, bound", [("CMI", (106 + 105) * M), ("MPWR", (29151 + 4103 + 587) * 1000)])
def test_interest_that_is_only_part_known_gives_an_upper_bound_not_a_figure(ticker, bound):
    detail, _ = income(ticker, checked(ticker, "interest_income_upper_bound"))
    assert (detail["status"], detail["value"]) == ("not_reported", None)
    assert (detail["upper_bound"]["value"], detail["upper_bound"]["strict"]) == (Decimal(bound), True)


def test_a_segments_interest_income_is_not_the_total():
    # CMI's engine segment alone reports $37m under the same tag.
    filing = recorded("CMI", "2025-12-31", "x")
    ref = {"concept": "us-gaap:InterestIncomeOperatingAndNonoperating"}
    assert any(f.concept == ref["concept"] and f.value == 37 * M for f in filing.facts)
    with pytest.raises(filed_figures.NotFiled):
        filed_figures.read(filing, {"add": [ref]}, *YEARS["CMI"])


BROAD = {"tag": "InterestAndOtherIncome", "value": Decimal("3010000"), "strict": True}


def test_a_broad_tag_the_filer_shows_as_interest_income_alone_is_the_figure():
    detail, _ = income("IDXX", labels="idxx", bound=BROAD)
    assert (detail["status"], detail["value"], detail["upper_bound"]) == ("reported", Decimal("3010000"), None)


@pytest.mark.parametrize("labels", ["cost", None])  # "Interest income and other, net"; no labels filed
def test_a_broad_tag_shown_with_other_income_stays_an_upper_bound(labels):
    bound = {**BROAD, "value": Decimal(711 * M)}
    detail, _ = income("COST", labels=labels, bound=bound)
    assert (detail["status"], detail["value"], detail["upper_bound"]) == ("not_reported", None, bound)


def test_shown_labels_leave_out_the_taxonomys_own_name():
    def shown(name):
        return parse_shown_labels((FIXTURES / f"gap_labels_{name}.xml").read_text(), "us-gaap:InterestAndOtherIncome")
    assert shown("idxx") == shown("fast") == {"interest income"}
    assert shown("cost") == {"interest income and other, net"}
    text = (FIXTURES / "gap_labels_idxx.xml").read_text()
    assert parse_shown_labels(text, "us-gaap:InterestIncomeOther") == set()


def test_an_unreadable_filing_leaves_the_figure_unknown_with_a_note():
    class Down(Filings):
        def filing_for_period(self, ticker, period):
            raise UpstreamDataError("SEC request failed")
    fin = {"cik": CIKS["GE"], "balance_sheet_date": "2026-09-30", "tangible_assets": None, "cash_equivalents": None,
           "interest_income_detail": None}
    notes = filing_gaps.fill("GE", fin, Down(None))
    assert fin["tangible_assets"] is None and "could not be read" in notes[0]

