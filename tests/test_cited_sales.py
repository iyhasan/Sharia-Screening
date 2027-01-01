import copy
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.exceptions import ValidationError
from sharia_screener.models import FigureRange
from test_company_reviews import CIK, entry
from test_industry_table import FINANCIALS
from test_industry_unknown import local

START, END = date(2025, 1, 1), date(2025, 12, 31)


def line(amount=30, holds="only", name="Premiums", **changes):
    return {"line": name, "amount": amount, "holds": holds, "quote": f"{name} | $ | {amount} | 25",
            "url": "https://www.sec.gov/x.htm", **changes}


def sales(*lines, **changes):
    return {"period_start": "2025-01-01", "period_end": "2025-12-31", "lines": list(lines) or [line()], **changes}


ALL = {"covers_all": "the note lists every line of business"}


def screen(cited, status="approved", rulings=None, **figures):
    """Total income 1,000 with interest income of 10, so the 5% limit is 50."""
    provider = local({"sic_code": "6324", "cik": CIK}, {**FINANCIALS, "total_income": 1000, "non_permissible_income": 10})
    given = provider.get_financials("TEST")
    given.income_period_start, given.income_period_end = START, END
    given.prohibited_revenue_found = Decimal(0)
    for name, value in figures.items():
        setattr(given, name, value)
    provider.get_financials = lambda ticker: given
    review = entry("mixed", status, **({"prohibited_sales": cited} if cited else {}))
    return ScreenEngine(provider, company_reviews={CIK: review}, rulings=rulings).screen(
        "TEST", fail_on_insufficient_data=False)


def income(result):
    return result.status, result.screens["non_permissible_income"]["status"]


def test_an_exact_figure_is_added_to_interest_and_purified():
    result = screen(sales(line(30), **ALL))
    assert income(result) == ("compliant", "pass")
    assert result.wash_percentage == Decimal("4.00") and result.purification["status"] == "computed"
    assert "the note lists every line of business" in result.report
    assert income(screen(sales(line(41), **ALL))) == ("non_compliant", "fail")


def test_a_wider_line_decides_only_when_both_ends_agree():
    result = screen(sales(line(39, "some", "Grocery"), **ALL))
    assert income(result) == ("compliant", "pass")
    assert result.purification["status"] == "maximum"
    assert result.purification["maximum"]["non_permissible_income"] == 49
    result = screen(sales(line(400, "some", "Grocery"), **ALL))
    assert income(result) == ("insufficient_data", "unknown")
    assert income(screen(sales(line(41), line(400, "some", "Grocery"), **ALL)))[0] == "non_compliant"


def test_without_covers_all_the_figures_can_only_fail():
    assert income(screen(sales(line(30)))) == ("insufficient_data", "unknown")
    assert income(screen(sales(line(41)))) == ("non_compliant", "fail")
    assert income(screen(sales(line(1, "some", "Grocery")))) == ("insufficient_data", "unknown")


@pytest.mark.parametrize("figures", [
    {"income_period_end": date(2026, 1, 31)}, {"income_period_start": date(2025, 2, 1)},
    {"income_period_start": None}, {"statement_currency": {"currency": "EUR"}},
])
@pytest.mark.parametrize("amount", [30, 900])
def test_figures_of_another_period_or_currency_neither_clear_nor_fail(figures, amount):
    result = screen(sales(line(amount), **ALL), **figures)
    assert income(result) == ("insufficient_data", "unknown")
    assert screen(sales(line(amount), **ALL), "proposed", **figures).reason_codes == ["industry_unknown"]


def test_figures_above_total_income_are_not_used():
    assert income(screen(sales(line(1001, quote="Premiums 1,001"), **ALL))) == ("insufficient_data", "unknown")


@pytest.mark.parametrize("cited, expected", [
    (sales(line(0), **ALL), ("insufficient_data", ["industry_unknown"])),
    (sales(line(30), **ALL), ("insufficient_data", ["industry_unknown"])),
    (sales(line(900, "some"), **ALL), ("insufficient_data", ["industry_unknown"])),
    (sales(line(60)), ("non_compliant", ["non_permissible_income_exceeded"])),
])
def test_a_proposed_entry_only_makes_the_screen_stricter(cited, expected):
    result = screen(cited, "proposed")
    assert (result.status, result.reason_codes) == expected


def test_unknown_interest_income_still_blocks_a_pass_but_not_a_failure():
    unknown = {"non_permissible_income": None, "unknown_reasons": {"non_permissible_income": "no interest line"}}
    result = screen(sales(line(0), **ALL), **unknown)
    assert income(result) == ("insufficient_data", "unknown") and "no interest line" in result.report
    assert income(screen(sales(line(60)), **unknown)) == ("non_compliant", "fail")
    ranged = {**unknown, "ranges": {"non_permissible_income": FigureRange(Decimal(0), Decimal(15), "wider line")}}
    assert income(screen(sales(line(30), **ALL), **ranged)) == ("compliant", "pass")
    assert income(screen(sales(line(40), **ALL), **ranged)) == ("insufficient_data", "unknown")


def test_revenue_the_provider_already_counted_is_not_added_to_the_low_end():
    # 45 = interest 10 + prohibited segment 35, which may be the same sales as the cited 38.
    counted = {"non_permissible_income": Decimal(45), "prohibited_revenue_found": Decimal(35)}
    result = screen(sales(line(38), **ALL), **counted)
    known = result.screens["non_permissible_income"]["range"]
    assert result.status == "insufficient_data" and (known["low"], known["high"]) == (48, 83)
    known = screen(sales(line(38), **ALL), **{**counted, "prohibited_revenue_found": None}).screens[
        "non_permissible_income"]["range"]
    assert known["low"] == 45


def test_the_stay_unknown_ruling_ignores_the_range_but_keeps_the_known_part():
    exact = {"unclear_figures": "stay_unknown"}
    assert income(screen(sales(line(5, "some"), **ALL), rulings=exact)) == ("insufficient_data", "unknown")
    assert income(screen(sales(line(60)), rulings=exact)) == ("non_compliant", "fail")


def test_an_entry_without_figures_never_clears():
    assert screen(None).reason_codes == ["industry_unknown"]
    assert screen(None, "proposed").reason_codes == ["industry_unknown"]


def test_a_quote_may_print_the_amount_in_millions():
    ScreenEngine(local({}), company_reviews={CIK: entry("mixed", prohibited_sales=sales(
        line("31387000000", quote="Commercial | 31,387 | 34,416"), line(7407700000, name="Food", quote="Food $ 7,407.7")))})


def share(percent="4.0", of=1000, field="percent", **changes):
    return {"line": "Alcohol", field: percent, "of_amount": of, "holds": "only",
            "quote": f"Alcohol was {percent}% of sales.", "of_quote": f"Sales $ {of:,}",
            "url": "https://www.sec.gov/x.htm", **changes}


def test_a_stated_share_counts_from_the_low_end_of_its_rounding():
    """4.0% of 1,000 is 39.5 to 40.5; with interest of 10 the limit of 50 lies inside."""
    result = screen(sales(share("4.0"), **ALL))
    known = result.screens["non_permissible_income"]["range"]
    assert (known["low"], known["high"]) == (Decimal("49.5"), Decimal("50.5"))
    assert income(result) == ("insufficient_data", "unknown") and "4.0% of sales of 1000" in result.report
    assert income(screen(sales(share("4.1")))) == ("non_compliant", "fail")
    assert income(screen(sales(share("4")))) == ("insufficient_data", "unknown")
    assert income(screen(sales(share("3.8"), **ALL))) == ("compliant", "pass")


def test_the_share_may_be_what_the_filing_leaves_over():
    assert income(screen(sales(share("91.1", field="percent_allowed")))) == ("non_compliant", "fail")
    assert income(screen(sales(share("96.2", field="percent_allowed"), **ALL))) == ("compliant", "pass")
    assert "all but 91.1% of sales" in screen(sales(share("91.1", field="percent_allowed"))).report


def test_shares_of_several_brands_and_amounts_add_up():
    brands = share("11", 300), share("23", 100, line="Alcohol, second brand")
    assert income(screen(sales(*brands))) == ("non_compliant", "fail")
    assert income(screen(sales(share("11", 300)))) == ("insufficient_data", "unknown")
    assert income(screen(sales(share("11", 300), line(10)))) == ("non_compliant", "fail")
    assert income(screen(sales(share("8.8")), "proposed")) == ("non_compliant", "fail")


def changed(**changes):
    return {**copy.deepcopy(sales()), **changes}


@pytest.mark.parametrize("cited", [
    "30", {}, changed(lines=[]), changed(period_end="FY2025"), changed(period_end="2024-12-31"),
    changed(coversall="typo"), changed(covers_all=""), changed(covers_all=True),
    sales(line(30.0)), sales(line("-30")), sales(line("NaN")), sales(line(True)), sales(line(holds="most")),
    sales(line(quote="Premiums | 130 | 30,000 | 30.5")), sales(line(quote="")),
    sales(line(url="https://news.example.com/x")), sales(line(url="http://www.sec.gov/x")),
    sales(line(), line()), sales({**line(), "note": "x"}),
    sales(share(4.0)), sales(share("101")), sales(share("-4")), sales(share(quote="Alcohol was 14.0% of sales.")),
    sales(share(quote="Alcohol was 4.0 of sales.")), sales(share(of_quote="Sales $ 900")), sales(share(of_quote=None)),
    sales(share(amount=40)), sales(share(percent_allowed="96.0")), sales({**line(), "percent": "4"}),
])
def test_unclear_figures_stop_before_any_screen(cited):
    with pytest.raises(ValidationError):
        ScreenEngine(local({}), company_reviews={CIK: entry("mixed", prohibited_sales=cited)})


@pytest.mark.parametrize("classification", ["permitted", "prohibited", "review"])
def test_only_a_mixed_entry_takes_figures(classification):
    with pytest.raises(ValidationError):
        ScreenEngine(local({}), company_reviews={CIK: entry(classification, prohibited_sales=sales())})
