"""Bounds of an unclear figure, on the balance-sheet lines and figures (in millions) of real filings of 2026."""
from decimal import Decimal

import pytest

from sharia_screener.datasources.figure_ranges import (
    debt_is_complete, debt_range, is_gross, other_interest_lines, securities_range, tangible_range,
)


def figures(**values):
    return {tag: Decimal(value) for tag, value in values.items()}


def sheet(**totals):
    return {total: [(line, Decimal(1)) for line in lines.split()] for total, lines in totals.items()}


def bounds(known):
    return known.low, known.high


ADOBE = figures(LiabilitiesAndStockholdersEquity=29981, Liabilities=18217, StockholdersEquity=11764,
                LiabilitiesCurrent=11888, DebtCurrent=1597, AccountsPayableCurrent=529, AccruedLiabilitiesCurrent=2516,
                ContractWithCustomerLiabilityCurrent=7094, LongTermDebt=4766, OtherLiabilitiesNoncurrent=576)
ADOBE_SHEET = sheet(
    LiabilitiesAndStockholdersEquity="Liabilities StockholdersEquity",
    Liabilities="LiabilitiesCurrent LongTermDebt OtherLiabilitiesNoncurrent",
    LiabilitiesCurrent="DebtCurrent AccountsPayableCurrent AccruedLiabilitiesCurrent ContractWithCustomerLiabilityCurrent")


def test_debt_is_at_least_its_own_lines_and_at_most_the_liabilities_that_may_be_debt():
    known = debt_range(ADOBE, [ADOBE_SHEET])["interest_bearing_debt"]
    assert bounds(known) == (1597 + 4766, 18217 - 529 - 2516 - 7094)
    assert "Liabilities 18217" in known.why and "AccountsPayableCurrent 529" in known.why
    assert "OtherLiabilitiesNoncurrent" not in known.why


def test_a_note_figure_is_not_taken_off_total_liabilities():
    # Deferred revenue that is no line of the balance sheet may be inside a line already taken off.
    noted = {**ADOBE, "DeferredRevenueCurrent": Decimal(7000)}
    assert debt_range(noted, [ADOBE_SHEET]) == debt_range(ADOBE, [ADOBE_SHEET])


def test_debt_under_the_filers_own_tag_stays_in_the_upper_bound():
    # Deere: companyfacts has no figure for de_LongTermDebtAndFinanceLeasesNoncurrent (40,612).
    deere = figures(LiabilitiesAndStockholdersEquity=105568, Liabilities=77313, StockholdersEquity=28248,
                    DebtCurrent=15102, SecuredDebt=5503, DeferredIncomeTaxLiabilitiesNet=401)
    lines = sheet(LiabilitiesAndStockholdersEquity="Liabilities StockholdersEquity",
                  Liabilities="DebtCurrent SecuredDebt DeferredIncomeTaxLiabilitiesNet "
                              "de_LongTermDebtAndFinanceLeasesNoncurrent")
    assert debt_range(deere, [lines])["interest_bearing_debt"].high >= 15102 + 5503 + 40612


@pytest.mark.parametrize("current_debt_line, left_out", [("", False), ("DebtCurrent", True)])
def test_accrued_liabilities_are_left_out_only_beside_all_current_debt(current_debt_line, left_out):
    # FedEx puts 2,051 of current debt inside accrued liabilities, with no line for it.
    known = figures(LiabilitiesAndStockholdersEquity=92926, StockholdersEquity=34568, LiabilitiesCurrent=18840,
                    AccountsPayableCurrent=6959, AccruedLiabilitiesCurrent=9651, DebtCurrent=100)
    lines = sheet(LiabilitiesAndStockholdersEquity="LiabilitiesCurrent StockholdersEquity",
                  LiabilitiesCurrent=f"AccountsPayableCurrent AccruedLiabilitiesCurrent {current_debt_line}")
    high = debt_range(known, [lines])["interest_bearing_debt"].high
    assert high == 92926 - 34568 - 6959 - (9651 if left_out else 0)


def test_finance_leases_come_off_the_low_end_of_borrowings_only():
    # Honeywell's debt lines hold its finance leases.
    known = figures(LiabilitiesAndStockholdersEquity=53098, StockholdersEquity=22417, LiabilitiesCurrent=14911,
                    ShortTermBorrowings=2424, LongTermDebtAndCapitalLeaseObligationsCurrent=3783,
                    LongTermDebtAndCapitalLeaseObligations=10386, FinanceLeaseLiability=72)
    lines = sheet(
        LiabilitiesAndStockholdersEquity="LiabilitiesCurrent LongTermDebtAndCapitalLeaseObligations StockholdersEquity",
        LiabilitiesCurrent="ShortTermBorrowings LongTermDebtAndCapitalLeaseObligationsCurrent")
    ranges = debt_range(known, [lines])
    assert ranges["interest_bearing_debt"].low == 2424 + 3783 + 10386 - 72
    assert ranges["borrowings_and_finance_leases"].low == 2424 + 3783 + 10386


def test_a_note_total_does_not_raise_the_low_end_above_the_balance_sheet_lines():
    # Marathon Petroleum: 33,492 before unamortised discount, 33,022 on the balance sheet.
    known = figures(LiabilitiesAndStockholdersEquity=98612, StockholdersEquity=19307, DebtAndCapitalLeaseObligations=33492,
                    LongTermDebtAndCapitalLeaseObligationsCurrent=128, LongTermDebtAndCapitalLeaseObligations=32894)
    lines = sheet(LiabilitiesAndStockholdersEquity="LongTermDebtAndCapitalLeaseObligationsCurrent "
                                                   "LongTermDebtAndCapitalLeaseObligations StockholdersEquity")
    assert debt_range(known, [lines])["interest_bearing_debt"].low == 33022


def test_overlapping_debt_tags_without_a_structure_count_once_and_take_nothing_off_the_top():
    known = figures(Assets=1000, StockholdersEquity=600, LongTermDebt=150, SeniorNotes=120, AccountsPayableCurrent=90)
    assert bounds(debt_range(known, [])["interest_bearing_debt"]) == (150, 400)


def test_the_larger_of_the_two_liability_totals_bounds_debt():
    known = {**ADOBE, "Liabilities": Decimal(15000)}
    assert debt_range(known, [])["interest_bearing_debt"].high == 29981 - 11764


def test_no_total_or_contradicting_figures_give_no_debt_range():
    assert debt_range(figures(LongTermDebt=10), []) is None
    assert debt_range(figures(Liabilities=5, LongTermDebt=10), []) is None


def test_lines_that_exceed_their_total_are_not_used():
    known = figures(Liabilities=100, AccountsPayableCurrent=80, DeferredRevenueCurrent=70)
    lines = sheet(LiabilitiesAndStockholdersEquity="Liabilities", Liabilities="AccountsPayableCurrent DeferredRevenueCurrent")
    assert debt_range(known, [lines])["interest_bearing_debt"].high == 100


WELLTOWER = figures(  # its 10-Q of 2026-09-30, in thousands
    LiabilitiesAndStockholdersEquity=73711333, Liabilities=23847319, StockholdersEquity=48581993,
    StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest=49626933,
    RedeemableNoncontrollingInterestEquityOtherFairValue=237081, AccruedLiabilitiesAndOtherLiabilities=2684098,
    UnsecuredDebt=14686972, LineOfCredit=1041054, LongTermDebt=18154098, SeniorNotes=745400, FinanceLeaseLiability=476934,
    OperatingLeaseLiability=1491135, well_LeaseLiability=1968069, well_SecuredDebtExcludingPrivatePlacement=3467126)
WELLTOWER_SHEET = sheet(
    LiabilitiesAndStockholdersEquity="Liabilities RedeemableNoncontrollingInterestEquityOtherFairValue "
                                     "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    Liabilities="AccruedLiabilitiesAndOtherLiabilities UnsecuredDebt LineOfCredit well_LeaseLiability "
                "well_SecuredDebtExcludingPrivatePlacement")


def most_debt(known, lines):
    return debt_range(known, [lines])["borrowings_and_finance_leases"].high


def test_liabilities_stand_as_the_total_only_when_the_balance_sheet_shows_nothing_else_is_owed():
    def total(known, lines=WELLTOWER_SHEET):
        return next(w for w in ("at most Liabilities ", "at most LiabilitiesAndStockholdersEquity less equity ")
                    if w in debt_range(known, [lines])["interest_bearing_debt"].why)
    assert total(WELLTOWER) == "at most Liabilities "
    one_off = {**WELLTOWER, "LiabilitiesAndStockholdersEquity": Decimal(73711334)}
    assert "less equity" in total(one_off)
    more = {**WELLTOWER_SHEET, "LiabilitiesAndStockholdersEquity": [
        *WELLTOWER_SHEET["LiabilitiesAndStockholdersEquity"], ("LiabilitiesSubjectToCompromise", Decimal(1))]}
    owed = {**WELLTOWER, "LiabilitiesSubjectToCompromise": Decimal(9), "LiabilitiesAndStockholdersEquity": Decimal(73711342)}
    assert "less equity" in total(owed, more)


VENTAS = figures(LiabilitiesAndStockholdersEquity=30625, Liabilities=14273, StockholdersEquity=15807, CommercialPaper=17,
                 DebtLongtermAndShorttermCombinedAmount=12437, OperatingLeaseLiability=231)
VENTAS_SHEET = sheet(LiabilitiesAndStockholdersEquity="Liabilities StockholdersEquity",
                     Liabilities="DebtLongtermAndShorttermCombinedAmount OperatingLeaseLiability vtr_Other")


def test_the_combined_total_is_all_debt_only_as_a_line_of_the_balance_sheet():
    combined = [("DebtLongtermAndShorttermCombinedAmount", Decimal(12437))]
    assert debt_is_complete(VENTAS, [VENTAS_SHEET], combined)
    assert not debt_is_complete(VENTAS, [sheet(LiabilitiesAndStockholdersEquity="Liabilities StockholdersEquity")], combined)
    assert not debt_is_complete(VENTAS, [], combined)


def test_an_instrument_is_all_debt_only_when_the_liabilities_add_up_with_it():
    notes = [("ConvertibleLongTermNotesPayable", Decimal(300))]
    known = figures(LiabilitiesAndStockholdersEquity=1000, StockholdersEquity=600, AccountsPayableCurrent=100,
                    ConvertibleLongTermNotesPayable=300)
    lines = "AccountsPayableCurrent ConvertibleLongTermNotesPayable StockholdersEquity"
    assert debt_is_complete(known, [sheet(LiabilitiesAndStockholdersEquity=lines)], notes)
    # 50 more of liabilities, under a tag of the filer's own.
    short = {**known, "StockholdersEquity": Decimal(550)}
    assert not debt_is_complete(short, [sheet(LiabilitiesAndStockholdersEquity=lines + " x_TermLoan")], notes)
    # The instrument is a note figure, not a line.
    assert not debt_is_complete(known, [sheet(LiabilitiesAndStockholdersEquity="AccountsPayableCurrent x_Debt")], notes)


def test_debt_not_shown_to_be_all_of_it_is_the_low_end():
    # Without the combined total Ventas shows 17 of debt and up to nearly all of its liabilities.
    known = {t: v for t, v in VENTAS.items() if t != "DebtLongtermAndShorttermCombinedAmount"}
    found = {"interest_bearing_debt": Decimal(20), "borrowings_and_finance_leases": Decimal(25)}
    ranges = debt_range(known, [VENTAS_SHEET], found)
    assert bounds(ranges["interest_bearing_debt"]) == (20, 30625 - 15807 - 231)
    assert ranges["borrowings_and_finance_leases"].low == 25


def test_unsplit_long_term_investments_are_none_or_all_securities():
    known = securities_range(figures(Assets=58183, LongTermInvestments=4066), [sheet(Assets="LongTermInvestments")])
    assert bounds(known) == (0, 4066)


def test_a_current_investment_line_is_certain_and_a_note_figure_is_not():
    on_the_face = figures(Assets=100, ShortTermInvestments=20, LongTermInvestments=30)
    in_a_note = figures(Assets=100, AvailableForSaleSecuritiesDebtSecuritiesCurrent=20, LongTermInvestments=30)
    assert bounds(securities_range(on_the_face, [sheet(Assets="ShortTermInvestments LongTermInvestments")])) == (20, 50)
    assert bounds(securities_range(in_a_note, [sheet(Assets="LongTermInvestments")])) == (0, 50)


def test_investments_under_the_filers_own_tag_get_the_rest_of_their_total():
    # Intel's intc_EquityInvestments has no figure in companyfacts.
    known = figures(Assets=228574, AssetsCurrent=82574, Goodwill=20465, OtherAssetsNoncurrent=116737, MarketableSecurities=311)
    lines = sheet(Assets="AssetsCurrent intc_EquityInvestments Goodwill OtherAssetsNoncurrent")
    assert bounds(securities_range(known, [lines])) == (0, 311 + 8798)


@pytest.mark.parametrize("sheets", [[], [sheet(Assets="x_Total", x_Total="x_Investments")]])
def test_no_upper_bound_when_the_investment_lines_cannot_all_be_read(sheets):
    known = securities_range(figures(Assets=100, ShortTermInvestments=5, LongTermInvestments=10), sheets)
    assert bounds(known) == (5, None)
    assert "no upper bound" in known.why


def test_the_upper_bound_is_never_below_the_filers_own_debt_security_totals():
    known = figures(Assets=100, LongTermInvestments=10, AvailableForSaleSecuritiesDebtSecurities=40)
    assert securities_range(known, [sheet(Assets="LongTermInvestments")]).high == 40


def test_tangible_assets_run_from_the_known_real_assets_to_all_that_may_be_physical():
    known = figures(Assets=1000, InventoryNet=100, OperatingLeaseRightOfUseAsset=50, Goodwill=300, OtherAssetsNoncurrent=80)
    lines = [sheet(Assets="InventoryNet OperatingLeaseRightOfUseAsset Goodwill OtherAssetsNoncurrent")]
    assert bounds(tangible_range(known, lines)) == (150, 700)
    assert bounds(tangible_range(known, [])) == (150, 1000)


def test_parts_of_an_inventory_count_at_the_low_end_with_the_property():
    known = figures(Assets=1000, PropertyPlantAndEquipmentNet=200, FinanceLeaseRightOfUseAsset=60,
                    InventoryHomesUnderConstruction=150, InventoryLandHeldForSale=40)
    assert bounds(tangible_range(known, [])) == (350, 1000)


@pytest.mark.parametrize("captions, gross", [
    (["Interest income", "Interest and Other Income"], True),  # Fastenal
    (["Interest income and other, net"], False),  # Costco
    (["Interest and other income (expense)"], False),
    (["Interest and other income, less foreign-exchange losses"], False),
    ([], False),
])
def test_only_a_caption_before_losses_and_expense_bounds_interest_income(captions, gross):
    assert is_gross(captions) is gross


@pytest.mark.parametrize("line, may_hold", [
    ("InterestAndDividendIncomeOperating", True),  # Ventas' loans, beside its InterestAndOtherIncome
    ("OtherNonoperatingIncomeExpense", True), ("x_FinancingRevenue", True), ("InterestIncomeExpenseNet", True),
    ("InterestExpense", False), ("InterestExpenseNonoperating", False), ("Revenues", False),
    ("IncomeLossFromEquityMethodInvestments", False), ("InterestAndOtherIncome", False),
])
def test_another_line_that_may_hold_interest_income_is_seen(line, may_hold):
    assert bool(other_interest_lines([line, "Revenues"], ["InterestAndOtherIncome"])) is may_hold
