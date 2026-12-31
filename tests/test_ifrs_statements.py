"""IFRS balance sheets: every line is sorted, and one that cannot be leaves the figure unknown."""
from decimal import Decimal

import pytest

from sharia_screener.datasources.ifrs_statements import figures
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.datasources.statement_lines import adds_up, reported

DAY, START = "2025-12-31", "2025-01-01"
ASSETS = {"CashAndCashEquivalents": 50, "Inventories": 150, "PropertyPlantAndEquipment": 600, "Goodwill": 200}
OWED = {"LongtermBorrowings": 200, "CurrentLeaseLiabilities": 20, "TradeAndOtherCurrentPayables": 180}


def linkbase(assets, owed):
    def link(role, total, lines):
        names = [total, *lines]
        locs = "".join(f'<link:loc x:label="{n}" x:href="t.xsd#{n.replace(":", "_")}"/>' for n in names)
        arcs = "".join(f'<link:calculationArc x:from="{total}" x:to="{n}" weight="1"/>' for n in lines)
        return locs + arcs

    body = link("a", "ifrs-full:Assets", assets) + link("b", "ifrs-full:EquityAndLiabilities",
                                                        ["ifrs-full:Equity", "ifrs-full:Liabilities"])
    body += link("c", "ifrs-full:Liabilities", owed)
    return ('<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:x="http://www.w3.org/1999/xlink">'
            f'<link:calculationLink x:role="r">{body}</link:calculationLink></link:linkbase>')


def named(lines):
    return {k if ":" in k else f"ifrs-full:{k}": v for k, v in lines.items()}


def read(assets=ASSETS, owed=OWED, notes=None, income=None, listed=None):
    """The figures of a filer with these lines; `listed` are the liability lines its linkbase names."""
    assets, owed = named(assets), named(owed)
    values = {**assets, **owed, "ifrs-full:Assets": 1000, "ifrs-full:Equity": 600, "ifrs-full:Liabilities": 400,
              **named(notes or {})}
    facts = [Fact(c, Decimal(v), "EUR", None, DAY, ()) for c, v in values.items()]
    facts += [Fact(c, Decimal(v), "EUR", START, DAY, ()) for c, v in named({"Revenue": 500, **(income or {})}).items()]
    filing = Filing("1", "acc", "20-F", DAY, "", tuple(facts))
    return figures(filing, filing, [linkbase(assets, named(listed or owed))])


def test_borrowings_leases_and_real_assets_are_read_from_a_sheet_that_adds_up():
    found = read()
    assert (found["interest_bearing_debt"], found["finance_leases"]) == (200, 20)
    assert (found["cash_equivalents"], found["interest_bearing_securities"]) == (50, 0)
    assert found["tangible_assets"] == 750


def test_ships_are_property():
    assert read(assets={**ASSETS, "PropertyPlantAndEquipment": 5, "Ships": 595})["tangible_assets"] == 750


def test_a_borrowing_the_list_of_lines_leaves_out_is_caught_by_the_total():
    # 200 of borrowings are listed, but the liabilities add up only with another 100.
    owed = {"LongtermBorrowings": 200, "TradeAndOtherCurrentPayables": 100}
    found = read(owed=owed)
    assert found["interest_bearing_debt"] is None and "adds up" in found["debt_problem"]


def test_a_filers_own_liability_tag_is_named_and_bounds_the_debt():
    found = read(owed={"LongtermBorrowings": 200, "abc:SpecialNotes": 60, "TradeAndOtherCurrentPayables": 140})
    assert found["interest_bearing_debt"] is None and "abc:SpecialNotes 60" in found["debt_problem"]
    assert found["ranges"]["interest_bearing_debt"][:2] == (200, 260)


def test_the_range_with_leases_says_what_the_leases_add():
    found = read(owed={"LongtermBorrowings": 200, "NoncurrentLeaseLiabilities": 40, "abc:SpecialNotes": 60,
                       "TradeAndOtherCurrentPayables": 100})
    low, high, why = found["ranges"]["borrowings_and_finance_leases"]
    assert (low, high) == (240, 300) and why.endswith("plus all lease liabilities 40")


def test_other_financial_liabilities_are_cleared_only_by_the_filers_own_borrowings_total():
    owed = {"LongtermBorrowings": 200, "OtherNoncurrentFinancialLiabilities": 60, "TradeAndOtherCurrentPayables": 140}
    assert read(owed=owed)["interest_bearing_debt"] is None
    assert read(owed=owed, notes={"Borrowings": 200})["interest_bearing_debt"] == 200
    assert read(owed=owed, notes={"Borrowings": 230})["interest_bearing_debt"] is None


def test_liabilities_held_for_sale_are_never_cleared():
    owed = {"LongtermBorrowings": 200, "LiabilitiesIncludedInDisposalGroupsClassifiedAsHeldForSale": 60,
            "TradeAndOtherCurrentPayables": 140}
    assert read(owed=owed, notes={"Borrowings": 200})["interest_bearing_debt"] is None


def test_leases_only_in_the_notes_bound_the_debt_unless_the_filer_splits_them():
    owed = {"LongtermBorrowings": 220, "TradeAndOtherCurrentPayables": 180}
    whole = read(owed=owed, notes={"LeaseLiabilities": 20})
    assert (whole["interest_bearing_debt"], whole["finance_leases"]) == (220, None)
    assert whole["ranges"]["borrowings_and_finance_leases"][:2] == (220, 240)
    split = read(owed=owed, notes={"LeaseLiabilities": 20, "Borrowings": 200})
    assert (split["interest_bearing_debt"], split["finance_leases"]) == (200, 20)


def test_leases_a_line_leaves_out_are_added_at_the_high_end():
    # 20 of current leases have a line; the notes give 50 in all, so 30 sit somewhere else.
    found = read(notes={"LeaseLiabilities": 50})
    assert found["finance_leases"] is None
    assert found["ranges"]["borrowings_and_finance_leases"][:2] == (220, 250)
    parts = read(owed={"LongtermBorrowings": 200, "TradeAndOtherCurrentPayables": 200},
                 notes={"CurrentLeaseLiabilities": 10, "NoncurrentLeaseLiabilities": 30})
    assert parts["ranges"]["borrowings_and_finance_leases"][:2] == (200, 240)


def test_leased_assets_with_no_lease_liability_anywhere_leave_the_debt_without_a_high_end():
    owed = {"LongtermBorrowings": 200, "TradeAndOtherCurrentPayables": 200}
    found = read(owed=owed, notes={"RightofuseAssets": 45})
    assert found["finance_leases"] is None
    assert found["ranges"]["borrowings_and_finance_leases"][:2] == (200, None)
    assert read(owed=owed)["finance_leases"] == 0


def test_no_borrowings_line_on_a_sheet_that_adds_up_is_no_debt():
    assert read(owed={"TradeAndOtherCurrentPayables": 400})["interest_bearing_debt"] == 0


@pytest.mark.parametrize("line, field", [
    ("OtherCurrentFinancialAssets", "interest_bearing_securities"),
    ("AssetsArisingFromExplorationForAndEvaluationOfMineralResources", "tangible_assets"),
])
def test_an_unclear_asset_line_leaves_only_its_own_figure_unknown(line, field):
    found = read(assets={**ASSETS, "Goodwill": 160, line: 40})
    assert found[field] is None and found["interest_bearing_debt"] == 200
    low, high, _ = found["ranges"][field]
    assert high - low == 40


@pytest.mark.parametrize("extra, value", [
    ({}, 10),
    ({"InterestReceivedClassifiedAsOperatingActivities": 12}, 10),
    ({"InterestReceivedClassifiedAsOperatingActivities": 40}, None),
    ({"InterestIncomeForFinancialAssetsMeasuredAtAmortisedCost": 18}, None),
])
def test_interest_income_shown_to_be_partial_is_unknown(extra, value):
    detail = read(income={"RevenueFromInterest": 10, "FinanceIncome": 60, **extra})["interest_income_detail"]
    assert detail["value"] == value
    assert (detail["upper_bound"] or {}).get("value") == (None if value else 60)


def test_finance_income_alone_is_only_an_upper_bound():
    detail = read(income={"FinanceIncome": 60})["interest_income_detail"]
    assert detail["status"] == "not_reported" and detail["upper_bound"]["value"] == 60


def test_a_rounded_repeat_does_not_hide_a_figure_but_a_conflict_does():
    def value(*values):
        facts = [Fact("ifrs-full:Equity", Decimal(v), "GBP", None, DAY, ()) for v in values]
        return reported(facts, "ifrs-full:Equity", None, DAY, "GBP")

    assert value("15956000000", "16000000000") == Decimal("15956000000")
    assert value("15956000000", "15800000000") is None


def test_rounded_lines_may_miss_a_rounded_total_by_their_rounding_only():
    lines = [Decimal(v) for v in (1_000_000, 2_000_000, 4_000_000)]
    million = Decimal(1_000_000)
    assert adds_up(lines, 8 * million, million) and not adds_up(lines, 10 * million, million)


def test_a_line_given_only_by_category_is_used_when_the_total_then_adds_up():
    def tangible(leased_out):
        values = {"Assets": 1000, "Equity": 600, "Liabilities": 400, "Inventories": 300, "TradeAndOtherCurrentPayables": 400}
        facts = [Fact(f"ifrs-full:{c}", Decimal(v), "EUR", None, DAY, ()) for c, v in values.items()]
        facts += [Fact("ifrs-full:PropertyPlantAndEquipment", Decimal(v), "EUR", None, DAY, (("a:LeaseAxis", member),))
                  for member, v in (("a:OwnUse", 500), ("a:LeasedOut", leased_out))]
        filing = Filing("1", "acc", "20-F", DAY, "", tuple(facts))
        sheet = linkbase(["ifrs-full:Inventories", "ifrs-full:PropertyPlantAndEquipment"], ["ifrs-full:TradeAndOtherCurrentPayables"])
        return figures(filing, filing, [sheet])["tangible_assets"]

    assert tangible(200) == 1000
    assert tangible(150) is None
