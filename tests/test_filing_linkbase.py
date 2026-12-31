"""Reading a filing's own balance-sheet structure and captions."""
from decimal import Decimal

import pytest

from recorded import FIXTURES, patch_network
from sharia_screener.datasources.filing_linkbase import FilingLinkbases, balance_sheets, captions, income_statement_lines
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

LABELS = """<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">
<link:labelLink><link:loc xlink:label="a" xlink:href="u.xsd#us-gaap_InterestAndOtherIncome"/>
<link:loc xlink:label="b" xlink:href="u.xsd#us-gaap_Assets"/>
<link:labelArc xlink:from="a" xlink:to="la"/><link:labelArc xlink:from="b" xlink:to="lb"/>
<link:label xlink:label="la" xlink:role="http://www.xbrl.org/2003/role/label">Interest income</link:label>
<link:label xlink:label="la" xlink:role="http://www.xbrl.org/2003/role/documentation">Net of losses.</link:label>
<link:label xlink:label="lb" xlink:role="http://www.xbrl.org/2003/role/label">Total</link:label>
</link:labelLink></link:linkbase>"""
BROKEN_ARC = ('<l:linkbase xmlns:l="http://www.xbrl.org/2003/linkbase"><l:calculationLink>'
              '<l:calculationArc weight="1"/></l:calculationLink></l:linkbase>')


def test_a_structure_inside_the_schema_file_is_read(monkeypatch):
    # Microsoft has no separate calculation linkbase.
    patch_network(monkeypatch)
    linkbases = FilingLinkbases(SecXbrlSource(user_agent="sharia-screener tests"))
    day = linkbases.sec.get_financials("MSFT")["balance_sheet_date"]
    (sheet,) = linkbases.balance_sheets("MSFT", day)
    assert ("LongTermInvestments", Decimal(1)) in [line for lines in sheet.values() for line in lines]
    assert linkbases.balance_sheets("MSFT", "1999-12-31") == []


def test_the_filers_own_lines_keep_their_prefix():
    sheets = balance_sheets((FIXTURES / "sec_structure_brk-b.xml").read_text())
    lines = {line for sheet in sheets for children in sheet.values() for line, _ in children}
    assert "StockholdersEquity" in lines and any(line.startswith("brka_") for line in lines)


def test_captions_leave_out_the_documentation_and_other_tags():
    assert captions(LABELS, "InterestAndOtherIncome") == ["Interest income"]
    assert captions(LABELS, "Revenues") == []


def calculation(total, *lines):
    locs = "".join(f'<link:loc xlink:label="{n}" xlink:href="u.xsd#us-gaap_{n}"/>' for n in (total, *lines))
    arcs = "".join(f'<link:calculationArc xlink:from="{total}" xlink:to="{n}" weight="1.0"/>' for n in lines)
    return (f'<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink">'
            f"<link:calculationLink>{locs}{arcs}</link:calculationLink></link:linkbase>")


def test_only_a_calculation_of_net_income_with_the_line_is_an_income_statement():
    tag = "InterestAndOtherIncome"
    assert income_statement_lines(calculation("NetIncomeLoss", "Revenues", tag), [tag]) == [[tag, "Revenues"]]
    assert income_statement_lines(calculation("NetIncomeLoss", "Revenues"), [tag]) == []
    # JCI has the tag only in a note on its financing charges.
    assert income_statement_lines(calculation("InterestIncomeExpenseNet", "InterestExpense", tag), [tag]) == []


@pytest.mark.parametrize("text", ["<not xml", BROKEN_ARC])
def test_a_malformed_structure_is_a_data_error(text):
    with pytest.raises(UpstreamDataError):
        balance_sheets(text)
