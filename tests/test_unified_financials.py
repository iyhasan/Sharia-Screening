from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener.datasources.sec_filing_source import Fact, Filing
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.models import ShareClasses
from stubs import StatementDatedCap


def interest_detail(value, status=None, upper_bound=None):
    return {
        "status": status or ("not_reported" if value is None else "reported"),
        "value": value, "tag": None if value is None else "InvestmentIncomeInterest", "operating": False,
        "period": "FY 2025-10-01 to 2026-09-30", "upper_bound": upper_bound, "notes": [],
    }


def sec_financials(interest_income=Decimal("5"), **overrides):
    figures = {
        "interest_bearing_debt": Decimal("100"),
        "total_income": Decimal("1000"),
        "total_assets": Decimal("2000"),
        "tangible_assets": Decimal("1500"),
        "cash_equivalents": Decimal("50"),
        "interest_bearing_securities": Decimal("0"),
        "finance_leases": Decimal("0"),
        "shares_outstanding": Decimal("10"),
        "interest_income_detail": interest_detail(interest_income),
        "as_of": "balance sheet 2026-09-30; income FY 2025-10-01 to 2026-09-30",
        "balance_sheet_date": "2026-09-30",
        "income_period_end": "2026-09-30",
    }
    figures.update(overrides)
    return figures


MARKET_CAP = Decimal("50000")


class FakeSec:
    def _get_cik(self, ticker):
        return None  # not registered, so there is no prospectus to read either

    def __init__(self, financials, segments=()):
        self.financials = financials
        self.segments = list(segments)

    def get_profile(self, ticker):
        return {"name": "TEST CO", "industry": "Services-Prepackaged Software", "sector": ""}

    def get_financials(self, ticker):
        return self.financials


class NoFilings:
    def latest_annual_filing(self, ticker):
        return None

    latest_filing = latest_annual_filing


class SegmentFiling:
    """A 10-K for the income period whose business segments are FakeSec's segments and add up to revenue, or to `total`
    when sales between them are taken out of it."""

    def __init__(self, segments, total=None):
        def revenue(value, *dims):
            return Fact("us-gaap:Revenues", value, "USD", "2025-10-01", "2026-09-30", dims)

        axis = "us-gaap:StatementBusinessSegmentsAxis"
        facts = [revenue(s["revenue"], (axis, f"x:{s['name'].replace(' ', '')}Member")) for s in segments]
        facts.append(revenue(total or sum((s["revenue"] for s in segments), Decimal("0"))))
        self.filing = Filing("1", "0000000001-26-000001", "10-K", "2026-09-30", "", tuple(facts))

    def latest_annual_filing(self, ticker):
        return self.filing

    latest_filing = latest_annual_filing


class DatedUnified(StatementDatedCap, UnifiedProvider):
    """Prices are tests/test_market_cap_date.py's subject; here the market cap is given."""

    def market_cap_for(self, ticker, method, financials, today):
        return super().market_cap_for(ticker, method, replace(financials, market_cap=self.cap), today)

    def _share_counts(self, ticker, companyfacts, notes):
        if self.shares is None:
            return super()._share_counts(ticker, companyfacts, notes)
        return self.shares, ShareClasses([], self.shares, None, Decimal("1"))


def build(sec, cap=MARKET_CAP, shares=Decimal("94")):
    unified = DatedUnified(sec_user_agent="sharia-screener-tests")
    unified.sec = sec
    unified.filings = SegmentFiling(sec.segments) if sec.segments else NoFilings()
    unified.cap, unified.shares = cap, shares
    return unified


@pytest.mark.parametrize(
    "sec_field, result_field",
    [("interest_bearing_debt", "interest_bearing_debt"), ("cash_equivalents", "interest_bearing_deposits")],
)
def test_reported_sec_zero_is_kept(sec_field, result_field):
    financials = build(FakeSec(sec_financials(**{sec_field: Decimal("0")}))).get_financials("TEST")

    assert getattr(financials, result_field) == Decimal("0")


@pytest.mark.parametrize("field", ["interest_bearing_debt", "total_income", "total_assets", "tangible_assets"])
def test_nothing_fills_a_missing_sec_statement_figure(field):
    # Bug 6b2d9164c26db4f9790477ae: another source's debt gave TSLA a compliant verdict.
    result = ScreenEngine(build(FakeSec(sec_financials(**{field: None})))).screen(
        "TEST", fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert field in result.missing_inputs


def test_missing_cash_makes_deposits_unknown_not_zero():
    unified = build(FakeSec(sec_financials(cash_equivalents=None)))

    financials = unified.get_financials("TEST")

    assert financials.interest_bearing_deposits is None
    assert "deposits are unknown, not 0" in financials.unknown_reasons["interest_bearing_deposits"]
    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)
    assert result.status == "insufficient_data"
    assert result.screens["deposits"]["status"] == "unknown"


def test_no_interest_or_segment_signal_leaves_non_permissible_income_unknown():
    unified = build(FakeSec(sec_financials(interest_income=None)))

    financials = unified.get_financials("TEST")

    assert financials.non_permissible_income is None
    assert financials.unknown_reasons["non_permissible_income"] == (
        "the SEC filing reports no interest income, so it is unknown, not 0"
    )


def test_reported_interest_income_still_screens():
    result = ScreenEngine(build(FakeSec(sec_financials()))).screen("TEST")

    assert result.status == "compliant"
    assert result.ratios["non_permissible_income_pct"] == Decimal("0.50")


def test_companyfacts_set_aside_by_the_filing_check_does_not_come_back():
    # Without a filing to confirm one class, companyfacts may count one class only:
    # the count is unknown, not companyfacts'.
    financials = build(FakeSec(sec_financials(shares_outstanding=Decimal("10"))), shares=None).get_financials("TEST")

    assert financials.outstanding_shares is None


def test_prohibited_segment_revenue_without_interest_income_is_only_part_of_the_total():
    segments = [{"name": "Brewery", "revenue": Decimal("20")}, {"name": "Software", "revenue": Decimal("980")}]
    financials = build(FakeSec(sec_financials(interest_income=None), segments)).get_financials("TEST")

    assert financials.non_permissible_income is None
    assert financials.unknown_reasons["non_permissible_income"].endswith(
        "; prohibited segment revenue of 20 is only part of the total"
    )


def test_unmatched_segments_without_interest_income_do_not_pass_at_zero():
    # Bug 6b23129eb2a8db9df80a1b4e: geographic segments matched no keyword, so
    # non-permissible income was 0 and the stock came out compliant.
    segments = [{"name": "Americas", "revenue": Decimal("600")}, {"name": "Europe", "revenue": Decimal("400")}]
    unified = build(FakeSec(sec_financials(interest_income=None), segments))

    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert result.ratios["non_permissible_income_pct"] is None
    assert result.screens["non_permissible_income"]["status"] == "unknown"
    assert result.wash_percentage is None and result.purification["status"] == "unknown"


def test_segment_revenue_adds_to_reported_interest_income():
    segments = [{"name": "Brewery", "revenue": Decimal("20")}]
    financials = build(FakeSec(sec_financials(), segments)).get_financials("TEST")

    assert financials.non_permissible_income == Decimal("25")
    assert set(financials.unknown_reasons) == {"market_cap"}


@pytest.mark.parametrize("names, expected", [
    (["Brewery", "Casino", "Software"], Decimal("20")),  # members add up to revenue: summed
    (["Brewery And Other", "Software"], None),  # a bundle is not counted
])
def test_prohibited_segments_on_one_axis(names, expected):
    segments = [{"name": n, "revenue": Decimal("10") if n != "Software" else Decimal("970")} for n in names]
    financials = build(FakeSec(sec_financials(interest_income=None), segments)).get_financials("TEST")

    assert financials.non_permissible_income_floor == expected
    assert financials.prohibited_revenue_found == (expected or 0)


def test_axes_are_never_added_together():
    sec = FakeSec(sec_financials(interest_income=None), [{"name": "Casino", "revenue": Decimal("40")},
                                                         {"name": "Hotels", "revenue": Decimal("960")}])
    unified = build(sec)
    filing = unified.filings.filing
    product = Fact("us-gaap:Revenues", Decimal("40"), "USD", "2025-10-01", "2026-09-30",
                   (("srt:ProductOrServiceAxis", "x:GamingCasinoMember"),))
    unified.filings.filing = Filing(filing.cik, filing.accession, "10-K", filing.report_date, "",
                                    filing.facts + (product,))

    assert unified.get_financials("TEST").non_permissible_income_floor == Decimal("40")


def test_a_filing_for_another_period_gives_no_segments():
    sec = FakeSec(sec_financials(interest_income=None, income_period_end="2025-09-30"),
                  [{"name": "Casino", "revenue": Decimal("40")}])
    financials = build(sec).get_financials("TEST")

    assert financials.non_permissible_income_floor is None
    assert "segment revenue: no SEC annual filing for the income period, so none was read" in financials.estimation_notes


@pytest.mark.parametrize("interest, segments, coverage", [
    (Decimal("5"), [{"name": "Software", "revenue": Decimal("1000")}], "complete"),
    (Decimal("5"), [], "lower_bound"),  # no segments read
    (Decimal("5"), [{"name": "Casino And Other", "revenue": Decimal("1000")}], "lower_bound"),
    (None, [{"name": "Software", "revenue": Decimal("1000")}], "unknown"),
])
def test_result_states_whether_non_permissible_income_is_complete(interest, segments, coverage):
    unified = build(FakeSec(sec_financials(interest), segments))

    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)

    assert result.non_permissible_income_coverage == coverage


INSURER_AND_CASINO = [{"name": "Life Insurance", "revenue": Decimal("30")}, {"name": "Casino", "revenue": Decimal("20")},
                      {"name": "Moving", "revenue": Decimal("955")}]


def overlapping(segments):
    """Segments that add up to more than the revenue of 1000, so some may hold others."""
    unified = build(FakeSec(sec_financials(Decimal("5")), segments))
    unified.filings = SegmentFiling(segments, Decimal("1000"))
    return unified


@pytest.mark.parametrize("segments, low, high", [
    (INSURER_AND_CASINO, "35", "55"),
    # "Other" may be anything, so none to all of it is prohibited.
    ([{"name": "Casino And Other", "revenue": Decimal("40")}, {"name": "Moving", "revenue": Decimal("960")}], "5", "45"),
])
def test_prohibited_revenue_that_is_not_fully_counted_is_a_range(segments, low, high):
    financials = overlapping(segments).get_financials("TEST")

    assert financials.non_permissible_income is None
    found = financials.ranges["non_permissible_income"]
    assert (found.low, found.high) == (Decimal(low), Decimal(high))
    assert financials.unknown_reasons["non_permissible_income"] == found.why


def test_a_minimum_under_the_limit_does_not_pass_the_income_check():
    # The larger line and the interest are 3.5% of income. With the other line it may be 5.5%.
    result = ScreenEngine(overlapping(INSURER_AND_CASINO)).screen("TEST", fail_on_insufficient_data=False)

    assert result.screens["non_permissible_income"]["status"] == "unknown"


def test_a_line_that_leaves_out_a_prohibited_activity_is_not_counted_as_it():
    # Snap-on reports "Product And Services Excluding Financial Services" beside "Financial Services".
    segments = [{"name": "Products Excluding Insurance", "revenue": Decimal("970")},
                {"name": "Insurance", "revenue": Decimal("30")}]
    financials = build(FakeSec(sec_financials(Decimal("5")), segments)).get_financials("TEST")

    assert financials.non_permissible_income == Decimal("35")


def test_a_minimum_above_all_income_decides_nothing():
    segments = [{"name": "Casino And Insurance", "revenue": Decimal("1100")}, {"name": "Casino", "revenue": Decimal("100")}]
    result = ScreenEngine(overlapping(segments)).screen("TEST", fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"


def test_reported_interest_income_names_its_tag_and_period():
    financials = build(FakeSec(sec_financials())).get_financials("TEST")

    assert "non_permissible_income includes SEC-reported interest income (InvestmentIncomeInterest, " \
        "FY 2025-10-01 to 2026-09-30)" in financials.estimation_notes


def test_reported_zero_interest_income_is_a_figure():
    financials = build(FakeSec(sec_financials(Decimal("0")))).get_financials("TEST")

    assert financials.non_permissible_income == Decimal("0")


def test_an_upper_bound_is_named_but_never_used():
    bound = {"tag": "InvestmentIncomeInterestAndDividend", "value": Decimal("1"), "strict": True}
    sec = FakeSec(sec_financials(interest_income_detail=interest_detail(None, upper_bound=bound)))
    financials = build(sec).get_financials("TEST")

    assert financials.non_permissible_income is None
    assert financials.non_permissible_income_floor is None
    assert "; InvestmentIncomeInterestAndDividend 1 is an upper bound only and is not used" in (
        financials.unknown_reasons["non_permissible_income"]
    )


def test_missing_non_permissible_income_screens_as_insufficient_data():
    unified = build(FakeSec(sec_financials(interest_income=None)))

    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)

    assert result.status == "insufficient_data"
    assert result.missing_inputs == ["non_permissible_income"]


@pytest.mark.parametrize(
    "brewery, status, screen",
    [
        (Decimal("60"), "non_compliant", "fail"),  # 6% of total income: the known part alone fails
        (Decimal("50"), "insufficient_data", "unknown"),  # exactly 5% is not over the limit
        (Decimal("20"), "insufficient_data", "unknown"),
    ],
)
def test_prohibited_segment_revenue_over_the_limit_fails_without_interest_income(brewery, status, screen):
    # Owner ruling 2026-12-17: if the known part is already over 5%, the unknown whole is too.
    segments = [{"name": "Brewery", "revenue": brewery}, {"name": "Software", "revenue": Decimal("900")}]
    unified = build(FakeSec(sec_financials(interest_income=None), segments))

    result = ScreenEngine(unified).screen("TEST", fail_on_insufficient_data=False)

    assert result.status == status
    assert result.screens["non_permissible_income"]["status"] == screen
    assert result.ratios["non_permissible_income_pct"] is None
    assert result.missing_inputs == ["non_permissible_income"]
    if status == "non_compliant":
        assert result.reason_codes == ["non_permissible_income_exceeded"]
        assert result.purification["status"] == "not_applicable"


def test_statement_dates_come_from_sec():
    financials = build(FakeSec(sec_financials())).get_financials("TEST")

    assert (financials.balance_sheet_date, financials.income_period_end) == (date(2026, 9, 30), date(2026, 9, 30))


@pytest.mark.parametrize("undated", ["balance_sheet_date", "income_period_end"])
def test_an_undated_figure_leaves_the_statement_date_unknown(undated):
    provider = build(FakeSec(sec_financials(**{undated: None})))
    financials = provider.get_financials("TEST")

    assert financials.balance_sheet_date is None
    result = ScreenEngine(provider).screen("TEST", fail_on_insufficient_data=False)
    assert (result.status, result.reason_codes) == ("insufficient_data", ["statement_date_unknown"])
    assert result.unknown_inputs[0]["input"] == "statement_date"
    assert "has no date; the statements' age cannot be checked" in result.report
