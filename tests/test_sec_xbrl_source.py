import json
from decimal import Decimal
from pathlib import Path

from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

FIXTURES = Path(__file__).parent / "fixtures"


def financials_for(payload):
    source = SecXbrlSource(user_agent="sharia-screener tests")
    source.get_company_facts = lambda ticker: payload
    return source.get_financials("TEST")


def fixture(name):
    return json.loads((FIXTURES / f"sec_companyfacts_{name}.json").read_text())


def test_latest_10q_quarter_is_not_used_as_annual_revenue():
    # MSFT's latest filing is the Q1 FY2027 10-Q (quarter to 2026-09-30).
    fin = financials_for(fixture("msft"))
    assert fin["total_income"] == Decimal("331839000000")
    assert "income FY 2025-07-01 to 2026-06-30" in fin["as_of"]
    assert "balance sheet 2026-09-30" in fin["as_of"]
    assert fin["total_assets"] == Decimal("779403000000")


def test_balance_sheet_items_share_one_date():
    payload = {"facts": {"us-gaap": {
        "Assets": {"units": {"USD": [{"end": "2026-06-30", "val": 1000, "form": "10-K", "fp": "FY"}]}},
        "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [
            {"end": "2025-06-30", "val": 300, "form": "10-K", "fp": "FY"},
        ]}},
    }}}
    fin = financials_for(payload)
    assert fin["total_assets"] == Decimal("1000")
    assert fin["cash_equivalents"] is None


def test_total_assets_from_the_other_side_of_the_balance_sheet():
    # SEI Investments tags Assets only with a consolidation label, which companyfacts leaves out.
    payload = gaap_payload(LiabilitiesAndStockholdersEquity=[instant("2026-09-30", 3200)])
    payload["facts"]["us-gaap"]["Assets"]["units"]["USD"] = [instant("2025-06-30", 2500)]
    fin = financials_for(payload)
    assert fin["total_assets"] == Decimal("3200")
    assert "balance sheet 2026-09-30" in fin["as_of"]


def test_assets_are_preferred_on_the_same_date():
    payload = gaap_payload(LiabilitiesAndStockholdersEquity=[instant("2026-06-30", 9999)])
    assert financials_for(payload)["total_assets"] == Decimal("10000")


def instant(end, val):
    return {"end": end, "val": val, "form": "10-K", "fp": "FY", "filed": "2026-08-01"}


def annual(start, end, val):
    return {"start": start, "end": end, "val": val, "form": "10-K", "fp": "FY", "filed": "2026-08-01"}


def gaap_payload(**tags):
    gaap = {"Assets": {"units": {"USD": [instant("2026-06-30", 10000)]}}}
    gaap.update({tag: {"units": {"USD": entries}} for tag, entries in tags.items()})
    return {"facts": {"us-gaap": gaap}}


def test_long_term_debt_current_portion_not_double_counted():
    # AAPL 2026-09-26: LongTermDebt 78,114m includes LongTermDebtCurrent 9,906m; plus commercial paper 1,997m.
    assert financials_for(fixture("aapl"))["interest_bearing_debt"] == Decimal("80111000000")


def test_stale_debt_tag_ignored():
    payload = gaap_payload(
        LongTermDebt=[instant("2026-06-30", 500)],
        ShortTermBorrowings=[instant("2019-06-30", 70)],
    )
    assert financials_for(payload)["interest_bearing_debt"] == Decimal("500")
    # MSFT last tagged ShortTermBorrowings in 2018.
    assert financials_for(fixture("msft"))["interest_bearing_debt"] == Decimal("35481000000")


def test_debt_current_replaces_its_components():
    payload = gaap_payload(
        DebtCurrent=[instant("2026-06-30", 50)],
        LongTermDebt=[instant("2026-06-30", 200)],
        LongTermDebtCurrent=[instant("2026-06-30", 30)],
        ShortTermBorrowings=[instant("2026-06-30", 20)],
    )
    assert financials_for(payload)["interest_bearing_debt"] == Decimal("220")


def test_debt_current_without_noncurrent_split_is_undetermined():
    payload = gaap_payload(DebtCurrent=[instant("2026-06-30", 50)], LongTermDebt=[instant("2026-06-30", 200)])
    assert financials_for(payload)["interest_bearing_debt"] is None


FY = ("2025-07-01", "2026-06-30")


def interest_for(**tags):
    payload = gaap_payload(Revenues=[annual(*FY, 5000)], **{t: [annual(*FY, v)] for t, v in tags.items()})
    return financials_for(payload)["interest_income_detail"]


def test_interest_income_is_read_for_the_annual_period_of_revenue():
    payload = gaap_payload(
        Revenues=[annual(*FY, 5000)],
        InvestmentIncomeInterest=[annual("2024-07-01", "2025-06-30", 60)],
    )
    detail = financials_for(payload)["interest_income_detail"]
    assert (detail["status"], detail["value"]) == ("not_reported", None)


def test_interest_only_tag_is_the_figure():
    detail = interest_for(InvestmentIncomeInterest=60, InvestmentIncomeInterestAndDividend=100)
    assert (detail["status"], detail["value"], detail["tag"]) == ("reported", Decimal("60"), "InvestmentIncomeInterest")
    assert detail["operating"] is False


def test_interest_income_other_is_an_interest_only_figure():
    # Alphabet tags the "Interest income" line of its other income note this way.
    detail = interest_for(InterestIncomeOther=70)
    assert (detail["status"], detail["value"], detail["operating"]) == ("reported", Decimal("70"), False)


def test_two_interest_only_tags_are_not_added():
    detail = interest_for(InvestmentIncomeInterest=60, InterestIncomeOperating=90)
    assert (detail["value"], detail["tag"], detail["operating"]) == (Decimal("90"), "InterestIncomeOperating", True)
    assert detail["notes"] == ["InvestmentIncomeInterest 60 also reported, not added: it may overlap InterestIncomeOperating"]


def test_reported_zero_is_zero():
    detail = interest_for(InvestmentIncomeInterest=0)
    assert (detail["status"], detail["value"]) == ("reported_zero", Decimal("0"))


def test_interest_and_dividends_is_an_upper_bound_never_the_value():
    # Dividends are outside npi_scope (owner_default), so interest plus dividends is only a ceiling.
    detail = interest_for(InvestmentIncomeInterestAndDividend=100)
    assert (detail["status"], detail["value"]) == ("not_reported", None)
    assert detail["upper_bound"] == {"tag": "InvestmentIncomeInterestAndDividend", "value": Decimal("100"), "strict": True}


def test_two_upper_bound_lines_are_added_since_each_may_hold_other_interest():
    # VTR 2025: 22,593k on its loans and 21,010k of interest and other income are separate lines.
    detail = interest_for(InterestAndDividendIncomeOperating=22593, InterestAndOtherIncome=21010)
    assert detail["upper_bound"]["value"] == Decimal("43603")
    # One of them at 0 does not show there is no interest.
    detail = interest_for(InterestAndDividendIncomeOperating=22593, InterestAndOtherIncome=0)
    assert (detail["status"], detail["upper_bound"]["value"]) == ("not_reported", Decimal("22593"))
    # The same amount under two tags is one line tagged twice.
    detail = interest_for(InterestAndDividendIncomeOperating=100, InterestAndOtherIncome=100)
    assert detail["upper_bound"]["value"] == Decimal("100")


def test_strict_upper_bound_of_zero_shows_no_interest():
    detail = interest_for(InterestAndDividendIncomeOperating=0)
    assert (detail["status"], detail["value"]) == ("reported_zero", Decimal("0"))


def test_investment_income_net_is_only_roughly_an_upper_bound():
    # Net of investment expense: 0 does not show that interest income is 0.
    detail = interest_for(InvestmentIncomeNet=0)
    assert (detail["status"], detail["value"]) == ("not_reported", None)
    assert detail["upper_bound"]["strict"] is False


def test_shares_outstanding_read_from_dei():
    # Cover page of MSFT's 10-Q for the quarter to 2026-09-30.
    assert financials_for(fixture("msft"))["shares_outstanding"] == Decimal("7426194552")
    assert financials_for(fixture("aapl"))["shares_outstanding"] == Decimal("14532182000")


def test_revenue_tagged_including_assessed_tax_is_the_annual_income():
    # CRWD (10-K for 2026-01-31), VLO and TJX tag their revenue line only this way.
    fin = financials_for(gaap_payload(
        RevenueFromContractWithCustomerIncludingAssessedTax=[annual("2025-07-01", "2026-06-30", 4812)],
        Revenues=[annual("2014-07-01", "2015-06-30", 100)],
    ))
    assert fin["total_income"] == Decimal("4812")
    assert fin["income_period_end"] == "2026-06-30"


def test_total_operating_revenue_wins_over_the_contract_part():
    # DUK 2025: 32,237m in all, of which 31,741m is from contracts with customers.
    period = ("2025-07-01", "2026-06-30")
    fin = financials_for(gaap_payload(
        RevenueFromContractWithCustomerIncludingAssessedTax=[annual(*period, 31741)],
        RegulatedAndUnregulatedOperatingRevenue=[annual(*period, 32237)],
    ))
    assert fin["total_income"] == Decimal("32237")
    # HUM tags its services revenue this way beside Revenues.
    fin = financials_for(gaap_payload(
        RevenueFromContractWithCustomerIncludingAssessedTax=[annual(*period, 5833)],
        Revenues=[annual(*period, 129000)],
    ))
    assert fin["total_income"] == Decimal("129000")
