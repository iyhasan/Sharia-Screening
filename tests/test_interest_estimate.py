"""Interest income a filing does not give: estimated from its balance sheets and the Federal Reserve's rates."""
import io
import zipfile
from datetime import date
from decimal import Decimal as D

import pytest

from sharia_screener import ScreenEngine, cited_sales
from sharia_screener.datasources import interest_estimate, interest_rates
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import FigureRange
from test_cited_sales import ALL, line, sales
from test_range_decisions import Stub

INCOME = "non_permissible_income"


def screen(profile="owner_default", estimate=None, known=0, proved=None, rulings=None, **changes):
    """`estimate`: the provider's estimate before any margin; `known`: prohibited sales; `proved`: a filed upper bound."""
    changes.setdefault(INCOME, None)
    stub = Stub({}, market_cap=1000, **changes)
    if estimate is not None:
        stub.financials.estimates = {INCOME: FigureRange(D(known), D(known + estimate), "ESTIMATE")}
    if proved is not None:
        stub.financials.ranges[INCOME] = FigureRange(D(0), D(proved), "filed")
    return ScreenEngine(stub, profile=profile, rulings=rulings or {}).screen("TEST", fail_on_insufficient_data=False)


# Total income is 1,000, so the limit is 50.
@pytest.mark.parametrize("profile, estimate, status", [
    ("owner_default", 25, "compliant"), ("owner_default", 26, "insufficient_data"), ("owner_default", 900, "insufficient_data"),
    ("owner_lenient", 50, "compliant"), ("owner_lenient", 51, "insufficient_data"), ("owner_default", None, "insufficient_data"),
])
def test_the_estimate_can_pass_but_never_fail(profile, estimate, status):
    result = screen(profile, estimate)
    assert result.status == status
    assert result.estimated_inputs == ([INCOME] if status == "compliant" else [])
    assert ("ESTIMATED" in result.report) == (status == "compliant")


@pytest.mark.parametrize("profile", ["owner_default", "owner_lenient"])
def test_the_amount_to_give_away_is_always_doubled_and_marked(profile):
    purification = screen(profile, 20).purification
    assert (purification["status"], purification["estimated"]) == ("maximum", True)
    assert purification["maximum"][INCOME] == 40 and "estimated" in purification["reason"]


def test_known_prohibited_sales_are_added_once_not_doubled():
    assert screen(estimate=10, known=30).purification["maximum"][INCOME] == 50
    assert screen(estimate=10, known=31).status == "insufficient_data"


@pytest.mark.parametrize("cited, high", [
    (sales(line(30), **ALL), 50), (sales(line(30, "some"), **ALL), 50), (sales(line(30)), None),
])
def test_cited_prohibited_sales_are_added_to_the_estimate_never_replaced_by_it(cited, high):
    stub = Stub({}, market_cap=1000, non_permissible_income=None)
    stub.financials.estimates = {INCOME: FigureRange(D(0), D(20), "ESTIMATE")}
    stub.financials.income_period_start, stub.financials.income_period_end = date(2025, 1, 1), date(2025, 12, 31)
    found = cited_sales.apply(stub.financials, cited).estimates
    assert (found[INCOME].high if found else None) == high


def test_filed_figures_come_before_the_estimate():
    exact = screen(estimate=900, non_permissible_income=10)
    assert (exact.status, exact.estimated_inputs, exact.purification["status"]) == ("compliant", [], "computed")
    lower = screen(estimate=20, proved=30)
    assert (lower.estimated_inputs, lower.purification["maximum"][INCOME], lower.purification["estimated"]) == ([], 30, False)
    between = screen("owner_lenient", estimate=20, proved=30)
    assert (between.estimated_inputs, between.purification["maximum"][INCOME]) == ([INCOME], 30)


def test_the_estimate_can_be_turned_off():
    result = screen(estimate=1, rulings={"undisclosed_interest": "stay_unknown"})
    assert (result.status, result.estimated_inputs) == ("insufficient_data", [])


def held(facts, start="2025-01-01", balance="2025-12-31"):
    data = {t: {"units": {"USD": [{"end": d} for d in values]}} for t, values in facts.items()}
    return interest_estimate.held(data, start, balance, lambda tag, on: facts.get(tag, {}).get(on))


def test_what_it_holds_is_read_at_every_balance_sheet_of_the_period():
    assets = {"2024-12-31": D(9), "2025-12-31": D(9)}
    cash = {"CashAndCashEquivalentsAtCarryingValue": {"2024-12-31": D(80), "2025-12-31": D(5)},
            "MarketableSecuritiesCurrent": {"2024-12-31": D(20)}}
    assert held({"Assets": assets, **cash}) == ({"2024-12-31": 100, "2025-12-31": 5}, None)
    assert held({"Assets": {"2025-12-31": D(9)}, **cash})[0] is None
    assert "lends" in held({"Assets": assets, **cash, "NotesReceivableNet": {"2025-12-31": D(1)}})[1]
    assert held({"Assets": assets}) == (None, "no cash or investments are reported")


@pytest.mark.parametrize("start, end, first, last, count", [
    ("2025-01-01", "2025-12-31", "2025-01", "2025-12", 12), ("2024-12-29", "2026-01-03", "2025-01", "2025-12", 12),
    ("2025-09-28", "2026-09-26", "2025-10", "2026-09", 12), ("2026-01-01", "2026-09-30", "2026-01", "2026-09", 9),
])
def test_a_52_or_53_week_year_has_twelve_months(start, end, first, last, count):
    found = interest_estimate.months(start, end)
    assert (found[0], found[-1], len(found)) == (first, last, count)


def test_each_month_takes_the_larger_balance_around_it_at_its_own_rate():
    rates = {"2025-01": D("0.12"), "2025-02": D("0.12"), "2025-03": D("0.12"), "2025-04": D("0.24")}
    earned = interest_estimate.most_earned(
        {"2024-12-31": D(100), "2025-03-31": D(300), "2025-04-30": D(50)}, D(0), "2025-01-01", "2025-04-30", lambda m: rates)
    assert earned == 3 + 3 + 3 + 6
    assert interest_estimate.most_earned({"2024-12-31": D(100)}, D(100), "2025-01-01", "2025-01-31", lambda m: rates) == 2


def release(*series):
    rows = "".join(f'<Series SERIES_NAME="{name}"><Obs OBS_STATUS="{status}" OBS_VALUE="{value}" TIME_PERIOD="2026-10-31"/></Series>'
                   for name, value, status in series)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as files:
        files.writestr("H15_data.xml", f"<DataSet>{rows}</DataSet>")
    return out.getvalue()


def test_only_rates_cash_can_be_placed_at_are_read():
    assert interest_rates.parse(release(
        ("RIFLGFCY10_N.M", "4.97", "A"), ("RIFSPFF_N.M", "10.1", "A"), ("RIFSPBLP_N.M", "17.00", "A"), ("RIFSRP_F02_N.M", "14", "A"),
        ("RIFLGFCY30_XII_N.M", "13", "A"), ("RIFLGFCY20_N.B", "15", "A"), ("RIFLGFCY20_N.M", "-9999", "ND"))) == {"2026-10": "10.1"}
    with pytest.raises(UpstreamDataError):
        interest_rates.parse(b"<html>")


def test_a_month_the_package_lacks_is_read_live_and_never_guessed(monkeypatch):
    calls = []
    monkeypatch.setattr(interest_rates, "_live", lambda: calls.append(1) or {"2031-01": "5"})
    assert interest_rates.highest(["2025-07"]) == {"2025-07": D("0.0492")} and not calls
    assert interest_rates.highest(["2025-07", "2031-01"])["2031-01"] == D("0.05")
    with pytest.raises(UpstreamDataError, match="2031-02"):
        interest_rates.highest(["2031-02"])
