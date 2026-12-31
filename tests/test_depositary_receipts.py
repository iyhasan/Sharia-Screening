"""How many ordinary shares one listed security stands for, and how many there are."""
from decimal import Decimal

import pytest

from sharia_screener.datasources.cover_page import listings
from sharia_screener.datasources.depositary_receipts import ordinary_shares, shares_per_listed
from sharia_screener.datasources.sec_filing_source import Fact, Filing

DAY = "2025-12-31"
CLASSES = "ifrs-full:ClassesOfShareCapitalAxis"
TSMC, NOVO, BP = "0001046179", "0000353278", "0000313807"


def cover(*rows):
    return "<xbrl>" + "".join(
        f'<dei:Security12bTitle contextRef="c{i}" id="t{i}">{title}</dei:Security12bTitle>'
        f'<dei:TradingSymbol contextRef="c{i}" id="s{i}">{symbol}</dei:TradingSymbol>'
        + (f'<dei:EntityListingDepositoryReceiptRatio contextRef="c{i}" decimals="0" unitRef="pure">{ratio}'
           "</dei:EntityListingDepositoryReceiptRatio>" if ratio else "")
        for i, (symbol, title, ratio) in enumerate(rows)) + "</xbrl>"


def filing(*rows, cik="1", facts=()):
    return Filing(cik, "0000000001-26-000001", "20-F", DAY, "", tuple(facts), listings(cover(*rows)))


def count(value, *dims, concept="dei:EntityCommonStockSharesOutstanding", end=DAY):
    return Fact(concept, Decimal(value), "shares", None, end, dims)


@pytest.mark.parametrize("title, ratio", [
    ("American Depositary Shares, each representing 20 B Shares, without par value", "20"),
    ("American Depositary Shares, each representing one half of one ordinary share", "0.5"),
    ("American&amp;#160;Depositary&amp;#160;Shares,&amp;#160;each&amp;#160;representing one half of one ordinary share", "0.5"),
    ("American Depositary Shares each representedby one Equity Share", "1"),
    ("American Depositary Shares (one American depositary share representing four Class A ordinary shares)", "4"),
    ("Common Shares, no par value", "1"),
])
def test_the_cover_page_wording_gives_the_ratio(title, ratio):
    found, source = shares_per_listed(filing(("ABC", title, None)), "abc")
    assert found == Decimal(ratio) and "cover page" in source


def test_the_cover_pages_own_ratio_fact_is_read():
    assert shares_per_listed(filing(("ABC", "American Depositary Shares", "8")), "ABC")[0] == Decimal("8")


def test_a_depositary_share_with_no_filed_ratio_is_unknown():
    ratio, why = shares_per_listed(filing(("ABC", "American Depositary Shares", None)), "ABC")
    assert ratio is None and "does not say of how many shares" in why


def test_two_filed_ratios_that_differ_are_unknown():
    ratio, why = shares_per_listed(filing(("ABC", "American Depositary Shares, each representing two shares", "8")), "ABC")
    assert ratio is None and "differ: 2, 8" in why


def test_the_depositary_title_wins_over_the_ordinary_shares_registered_beside_it():
    both = filing(("ABC", "Ordinary Shares", None), ("ABC", "American Depositary Shares", None))
    assert shares_per_listed(both, "ABC")[0] is None


def test_a_cover_page_that_calls_receipts_common_shares_is_corrected_from_the_filed_text():
    ratio, source = shares_per_listed(filing(("TSM", "Common Shares", None), cik=TSMC), "TSM")
    assert ratio == Decimal("5") and "0001628280-26-025362" in source


def test_a_ticker_the_cover_page_does_not_list_is_unknown():
    assert shares_per_listed(filing(("ABC", "Common Shares", None)), "XYZ")[0] is None


def test_shares_held_as_receipts_and_preference_shares_are_not_added():
    shares = ordinary_shares(filing(facts=[
        count(1000, (CLASSES, "ifrs-full:OrdinarySharesMember")), count(90, (CLASSES, "dei:AdrMember")),
        count(5, (CLASSES, "bp:FirstPreferenceSharesMember"))]), DAY)
    assert shares.count == Decimal("1000")
    assert any("already counted" in n for n in shares.notes) and any("preference" in n for n in shares.notes)


def test_unlisted_classes_count_by_the_rights_on_file_and_an_unknown_class_gives_no_count():
    facts = [count(100, (CLASSES, "nvo:AShareCapitalMember")), count(300, (CLASSES, "nvo:BShareCapitalMember"))]
    assert ordinary_shares(filing(cik=NOVO, facts=facts), DAY).count == Decimal("400")
    unknown = ordinary_shares(filing(facts=facts), DAY)
    assert unknown.count is None and "nvo:AShareCapitalMember" in unknown.problem


def test_the_lower_filed_count_stands_since_a_cover_count_may_hold_treasury_shares():
    facts = [count(1000), count(930, concept="ifrs-full:NumberOfSharesOutstanding"),
             count(800, concept="ifrs-full:NumberOfSharesOutstanding", end="2024-12-31")]
    assert ordinary_shares(filing(facts=facts), DAY).count == Decimal("930")


def test_a_statements_figure_for_the_shares_held_as_receipts_does_not_replace_the_cover_count():
    facts = [count(25932), count(5313, concept="ifrs-full:NumberOfSharesOutstanding")]
    assert ordinary_shares(filing(facts=facts), DAY).count == Decimal("25932")


def test_another_registrants_count_is_not_this_companys():
    facts = [count(1000), count(990, ("dei:LegalEntityAxis", "trp:PipeLinesMember"))]
    assert ordinary_shares(filing(facts=facts), DAY).count == Decimal("1000")
