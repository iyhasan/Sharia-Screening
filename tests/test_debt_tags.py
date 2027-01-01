"""The debt tag table: each structure sums once, and an unclear one is unknown, never a partial sum."""
from decimal import Decimal

import pytest

from sharia_screener.datasources.balance_sheet import interest_bearing_debt, reports_no_debt, tag_table


def debt(**tags):
    values = {t: Decimal(v) for t, v in tags.items()}
    return interest_bearing_debt(values.get, lambda t: t in values)


def test_every_concept_names_known_cells_and_every_identity_known_concepts():
    table = tag_table()["debt"]
    cells = {"short_term", "long_term_current", "long_term_noncurrent", "lease_current", "lease_noncurrent"}
    for tag, spec in table["concepts"].items():
        assert spec["level"] in ("total", "detail") and set(spec["cells"]) <= cells, tag
    for identity in table["identities"]:
        assert set(identity) <= set(table["concepts"])


def test_a_total_and_its_parts_count_once_and_leases_stay_apart():
    # AAPL 2026-09-26 in $m.
    d = debt(LongTermDebt=78114, LongTermDebtCurrent=9906, LongTermDebtNoncurrent=68208, CommercialPaper=1997,
             FinanceLeaseLiability=1456, FinanceLeaseLiabilityCurrent=700, FinanceLeaseLiabilityNoncurrent=756)
    assert (d.total, d.borrowings, d.finance_leases) == (81567, 80111, 1456)
    assert dict(d.components) == {"LongTermDebt": 78114, "FinanceLeaseLiability": 1456, "CommercialPaper": 1997}


def test_a_missing_part_is_derived_from_its_total():
    # DebtCurrent holds the current portion, so LongTermDebt is split to add only its non-current part.
    d = debt(DebtCurrent=500, LongTermDebt=2000, LongTermDebtCurrent=300)
    assert d.borrowings == 2200
    assert "LongTermDebt - LongTermDebtCurrent" in dict(d.components)


@pytest.mark.parametrize("tags, problem", [
    # TSLA: is LongTermDebt's current portion inside DebtCurrent? No part says.
    ({"DebtCurrent": 1311, "LongTermDebt": 7956}, "overlap without adding up"),
    # KO: notes and loans may be a separate short-term line or the long-term notes again.
    ({"LongTermDebtAndCapitalLeaseObligations": 36623, "LongTermDebtAndCapitalLeaseObligationsCurrent": 4923,
      "NotesAndLoansPayable": 73}, "cannot tell whether NotesAndLoansPayable"),
    # HON: the two readings of its totals differ by its finance leases.
    ({"LongTermDebtAndCapitalLeaseObligations": 10386, "LongTermDebtAndCapitalLeaseObligationsCurrent": 3783,
      "LongTermDebt": 14169, "FinanceLeaseLiability": 72}, "give different totals"),
    # Two instruments of one kind: separate issues or one inside the other?
    ({"ConvertibleLongTermNotesPayable": 500, "LongTermNotesPayable": 800}, "give different totals"),
    ({"LongTermDebt": 100, "SeniorNotes": 150}, "exceeds the debt lines that should hold it"),
])
def test_an_unclear_structure_is_unknown(tags, problem):
    d = debt(**tags)
    assert d.total is None and d.borrowings is None and problem in d.problem


def test_short_term_bank_loans_are_debt():
    # CL 2026-09-30 in $m: leaving the bank loans out gave 42.9% of assets instead of 46.1%.
    d = debt(LongTermDebtNoncurrent=7184, ShortTermBankLoansAndNotesPayable=532)
    assert d.borrowings == 7716


def test_current_secured_debt_beside_a_long_term_total_is_not_assumed_to_be_inside_it():
    # XYZ: its warehouse facilities are a line of their own beside long-term debt.
    d = debt(LongTermDebt=5723, SecuredDebtCurrent=447)
    assert d.total is None and "cannot tell whether SecuredDebtCurrent" in d.problem


def test_conflicting_figures_at_the_date_are_unknown():
    d = interest_bearing_debt(lambda t: None, lambda t: t == "LongTermDebt")
    assert d.total is None and "conflicting" in d.problem


def test_a_note_level_instrument_inside_the_totals_is_not_added():
    # HD: senior notes are the notes behind its long-term debt lines.
    d = debt(LongTermDebtAndCapitalLeaseObligations=42929, LongTermDebtAndCapitalLeaseObligationsCurrent=3945,
             SeniorNotes=43147, CommercialPaper=5609,
             FinanceLeaseLiabilityCurrent=307, FinanceLeaseLiabilityNoncurrent=2759)
    assert (d.total, d.borrowings, d.finance_leases) == (52483, 49417, 3066)
    assert any("finance leases inside" in n for n in d.notes)


def test_leases_held_in_a_total_with_no_lease_figure_are_counted_whole_with_a_note():
    d = debt(LongTermDebtAndCapitalLeaseObligations=1000, DebtCurrent=100)
    assert (d.borrowings, d.finance_leases) == (1100, 0)
    assert any("borrowings may include finance leases" in n for n in d.notes)


def test_a_total_that_differs_from_its_parts_gives_way_to_them():
    # AMZN reports LongTermDebt above LongTermDebtCurrent + LongTermDebtNoncurrent.
    d = debt(LongTermDebt=180887, LongTermDebtCurrent=6827, LongTermDebtNoncurrent=173125)
    assert d.borrowings == 179952
    assert any("the parts are used" in n for n in d.notes)


def test_convertible_notes_are_debt_and_a_reported_zero_adds_nothing():
    # AKAM: convertible notes only; AMGN-style LineOfCredit of 0 beside them.
    d = debt(ConvertibleNotesPayableCurrent=1148, ConvertibleLongTermNotesPayable=6419, LineOfCredit=0)
    assert d.borrowings == 7567
    assert "no short-term borrowings tag at the balance-sheet date, counted as none" in d.notes


def test_the_combined_debt_total_holds_the_instruments_beside_it():
    # VTR 2026-09-30: 17 of commercial paper inside the 12,437 on its balance sheet.
    d = debt(DebtLongtermAndShorttermCombinedAmount=12437, CommercialPaper=17)
    assert (d.borrowings, d.components) == (12437, [("DebtLongtermAndShorttermCombinedAmount", 12437)])
    assert "may be part of the debt" in d.unproven  # until it is found on the balance sheet


@pytest.mark.parametrize("combined", [45183, 23304])
def test_the_combined_total_gives_way_to_separate_debt_totals(combined):
    # WMT leaves its short-term borrowings out of it.
    d = debt(DebtLongtermAndShorttermCombinedAmount=combined, LongTermDebtCurrent=3221, LongTermDebtNoncurrent=41962,
             ShortTermBorrowings=12277)
    assert d.borrowings == 57460 and d.unproven is None
    assert any(n.startswith("DebtLongtermAndShorttermCombinedAmount") for n in d.notes)


@pytest.mark.parametrize("tags", [
    {"CommercialPaper": 17}, {"SeniorNotes": 500}, {"NotesPayable": 500}, {"ShortTermBorrowings": 6343},
    {"FinanceLeaseLiability": 44}, {"LineOfCredit": 0},
])
def test_debt_tags_without_a_long_term_total_do_not_show_all_the_debt(tags):
    assert "other debt may be left out" in debt(**tags).unproven


def test_a_long_term_total_shows_all_the_debt():
    assert debt(LongTermDebtNoncurrent=500, CommercialPaper=17).unproven is None
    assert debt(LongTermDebt=0).unproven is None


def test_no_debt_tag_is_not_no_debt():
    d = debt()
    assert d.total is None and d.problem == "no debt tag at the balance-sheet date"


LIABILITIES = dict(Liabilities=900, LiabilitiesCurrent=600, AccountsPayableCurrent=400, AccruedLiabilitiesCurrent=200,
                   OtherLiabilitiesNoncurrent=250, OperatingLeaseLiabilityNoncurrent=50)


def no_debt(**tags):
    values = {t: Decimal(v) for t, v in tags.items()}
    return reports_no_debt(values.get)


def test_liabilities_that_add_up_without_a_debt_line_show_no_debt():
    none, note = no_debt(**LIABILITIES)
    assert none and note.startswith("reports no debt")


@pytest.mark.parametrize("change", [
    {"LiabilitiesCurrent": 650},  # 50 of current liabilities under a tag the table does not know
    {"Liabilities": None},  # nothing to add up to
])
def test_liabilities_that_do_not_add_up_leave_debt_unknown(change):
    tags = {k: v for k, v in {**LIABILITIES, **change}.items() if v is not None}
    none, reason = no_debt(**tags)
    assert not none and reason


def test_total_liabilities_can_come_from_the_balance_sheet_total_less_equity():
    tags = {k: v for k, v in LIABILITIES.items() if k != "Liabilities"}
    assert no_debt(**tags, LiabilitiesAndStockholdersEquity=1500, StockholdersEquity=600)[0]


def test_one_line_tagged_as_short_term_and_as_current_long_term_debt_counts_once():
    # LITE at 2026-09-26, in $0.1m: current liabilities have no room for a second 13,603.
    assert debt(ShortTermBorrowings=13603, LongTermDebtCurrent=13603, LongTermDebtNoncurrent=393).total == 13996
    devon = {"LongTermDebtCurrent": 822, "LongTermDebt": 10636}
    assert debt(**devon, ShortTermBorrowings=822, CommercialPaper=0).total == 10636
    assert debt(**devon, ShortTermBorrowings=800).total == 11436
    # Commercial paper of that amount shows that it is a line of its own.
    assert debt(**devon, ShortTermBorrowings=822, CommercialPaper=822).total == 11458
