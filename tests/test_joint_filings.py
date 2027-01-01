"""One report for a listed company and its subsidiary (Cinemark; datasources/joint_filings.py)."""
from decimal import Decimal as D

import pytest

from sharia_screener.datasources.joint_filings import own_facts
from sharia_screener.datasources.sec_filing_source import parse_instance

CONTEXT = ('<context id="{id}"><entity><identifier scheme="s">1</identifier>{label}</entity>'
           '<period><instant>2025-12-31</instant></period></context>')
LABEL = '<segment><xbrldi:explicitMember dimension="dei:LegalEntityAxis">{}</xbrldi:explicitMember></segment>'
COVER = {"EntityCentralIndexKey": [("all", "0000000001")], "TradingSymbol": [("all", "CNK"), ("parent", "CNK")]}
FIGURES = [("us-gaap:Assets", "parent", 900), ("us-gaap:Assets", "sub", 700), ("us-gaap:Cash", "parent", 50)]


def read(cover=(), figures=()):
    texts = "".join(f'<dei:{tag} contextRef="{ctx}">{text}</dei:{tag}>'
                    for tag, rows in {**COVER, **dict(cover)}.items() for ctx, text in rows)
    numbers = "".join(f'<{tag} contextRef="{ctx}" unitRef="usd">{value}</{tag}>'
                      for tag, ctx, value in [*FIGURES, *figures])
    text = ('<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:us-gaap="u" xmlns:dei="d" xmlns:iso4217="i" '
            'xmlns:xbrldi="http://xbrl.org/2006/xbrldi">'
            + CONTEXT.format(id="all", label="") + CONTEXT.format(id="parent", label=LABEL.format("x:Parent"))
            + CONTEXT.format(id="sub", label=LABEL.format("x:Sub"))
            + '<unit id="usd"><measure>iso4217:USD</measure></unit>' + texts + numbers + "</xbrl>")
    facts = own_facts(parse_instance(text), text, "0000000001", "2025-12-31")
    return [(f.concept.split(":")[1], f.value) for f in facts if not f.dimensions]


def test_the_company_with_the_ticker_is_read_as_the_whole_report():
    assert read() == [("Assets", D(900)), ("Cash", D(50))]


@pytest.mark.parametrize("cover", [
    {"TradingSymbol": [("all", "CNK"), ("parent", "CNK"), ("sub", "CNKB")]},
    {"TradingSymbol": [("all", "CNK"), ("parent", "OTHER")]},
    {"TradingSymbol": [("parent", "CNK")]},
    {"TradingSymbol": [("all", "CNK")]},
    {"EntityCentralIndexKey": [("all", "0000000002")]},
], ids=["two tickers", "another ticker", "no unlabelled ticker", "no labelled ticker", "another company"])
def test_a_cover_page_that_leaves_doubt_changes_nothing(cover):
    assert read(cover) == []


def test_a_report_with_an_unlabelled_balance_sheet_is_left_alone():
    assert read(figures=[("us-gaap:Assets", "all", 1000)]) == [("Assets", D(1000))]


def test_a_figure_also_given_without_a_label_is_not_mixed_with_the_labelled_one():
    assert read(figures=[("us-gaap:Cash", "all", 60)]) == [("Assets", D(900)), ("Cash", D(60))]


UNLABELLED_TICKER = {"TradingSymbol": [("all", "CNK")]}


def cover_counts(*contexts):
    return [("dei:EntityCommonStockSharesOutstanding", ctx, 100) for ctx in contexts]


def test_the_balance_sheet_left_over_is_the_filers_when_the_cover_labels_only_the_subsidiary():
    assert ("Assets", D(900)) in read(UNLABELLED_TICKER, cover_counts("all", "sub"))


@pytest.mark.parametrize("contexts", [("all",), ("sub",), ("all", "sub", "parent")])
def test_a_share_count_that_does_not_tell_them_apart_changes_nothing(contexts):
    assert not [row for row in read(UNLABELLED_TICKER, cover_counts(*contexts)) if row[0] == "Assets"]
