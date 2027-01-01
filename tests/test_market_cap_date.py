"""market_cap_date: market cap on the balance-sheet date or averaged, from recorded prices and SEC data."""
from datetime import date
from decimal import Decimal

import pytest

from conftest import SCREENING_DATE
from recorded import RecordedPrices, load, patch_network
from sharia_screener import ScreenEngine, UnifiedProvider
from sharia_screener import market_cap_history as history
from sharia_screener.exceptions import UpstreamDataError
from sharia_screener.rulings import load_rulebook


@pytest.fixture
def unified(monkeypatch):
    patch_network(monkeypatch)
    return UnifiedProvider(sec_user_agent="sharia-screener tests")


def screen(provider, ticker, variant, profile=None, **kwargs):
    return ScreenEngine(provider, profile=profile, rulings={"market_cap_date": variant}).screen(ticker, **kwargs)


def nvda_close(day):
    return Decimal(load("price_history_nvda.json")["closes"][day])


def test_statement_date_is_the_close_times_the_count_on_or_before_the_balance_sheet_date(unified):
    result = screen(unified, "NVDA", "statement_date")
    basis = result.market_cap_basis
    assert basis["date"] == date(2026, 10, 25)
    # A Sunday: the last close is Friday's.
    assert basis["price"]["date"] == date(2026, 10, 23)
    assert basis["shares"]["as_of"] == date(2026, 8, 21)
    assert basis["value"] == (nvda_close("2026-10-23") * 24100000000).quantize(Decimal("1"))
    debt = unified.get_financials("NVDA").interest_bearing_debt
    assert result.methodologies["market_cap_method"]["ratios"]["debt_to_market_cap"] == (
        debt / basis["value"]).quantize(Decimal("0.0001"))
    assert "Market cap (statement_date)" in result.report
    assert not any(n.startswith("market cap is current") for n in result.estimation_notes)


def test_a_pre_split_count_meets_a_split_adjusted_close_on_one_basis():
    # NVDA 10-for-1, ex-date 2024-06-10. The 10-K cover count of 2024-02-16 is on the old
    # basis; the source's close of 2024-04-26 is restated to the new one, so the count is moved too.
    recorded = load("price_history_nvda.json")
    closes = {date.fromisoformat(d): Decimal(c) for d, c in recorded["closes"].items()}
    splits = [history.Split(date.fromisoformat(d), Decimal(r)) for d, r in recorded["splits"]]
    counts = history.unambiguous_counts(history.sec_share_counts(load("sec_share_history_nvda.json")), splits)
    cap = history.on_date(date(2024, 4, 28), closes, counts, splits, "x")
    assert (cap["shares"]["as_of"], cap["shares"]["shares"]) == (date(2024, 2, 16), Decimal("2500000000"))
    assert cap["shares"]["split_factor_to_today"] == 10
    actual_close = nvda_close("2024-04-26") * 10
    assert cap["value"] == (actual_close * 2500000000).quantize(Decimal("1"))


def test_a_count_restated_by_a_later_filing_is_not_used():
    counts = history.sec_share_counts(load("sec_share_history_nvda.json"))
    on_jan_28 = [c for c in counts if c.day == date(2024, 1, 28)]
    # The FY2025 10-K restates 2024-01-28 as 24,643,000,000 (post-split); the FY2024 10-K said 2,464,000,000.
    assert [(c.shares, c.filed) for c in on_jan_28] == [(Decimal("2464000000"), date(2024, 2, 21))]


def test_a_count_with_a_split_between_its_date_and_its_filing_is_dropped():
    split = [history.Split(date(2024, 6, 10), Decimal("10"))]
    straddles = history.ShareCount(date(2024, 5, 31), Decimal("1"), date(2024, 6, 20), "x")
    before = history.ShareCount(date(2024, 5, 24), Decimal("1"), date(2024, 5, 29), "x")
    assert history.unambiguous_counts([straddles, before], split) == [before]


def test_msci_m_averages_36_month_ends_across_the_split(unified):
    result = ScreenEngine(unified, profile="msci_m").screen("NVDA")
    basis = result.market_cap_basis
    assert basis["method"] == "average_36m_month_end"
    assert basis["window"]["points"] == 36
    assert (basis["window"]["first"], basis["window"]["last"]) == (date(2023, 12, 29), date(2026, 11, 30))
    assert basis["splits"] == [{"ex_date": date(2024, 6, 10), "ratio": Decimal("10")}]
    assert Decimal("1.5E12") < basis["value"] < Decimal("6E12")
    assert result.rulings["market_cap_date"]["citations"][0].startswith("MSCI")


def test_pre_split_month_ends_use_ten_times_the_close_with_the_old_basis_count():
    recorded = load("price_history_nvda.json")
    closes = {date.fromisoformat(d): Decimal(c) for d, c in recorded["closes"].items()}
    splits = [history.Split(date.fromisoformat(d), Decimal(r)) for d, r in recorded["splits"]]
    counts = history.unambiguous_counts(history.sec_share_counts(load("sec_share_history_nvda.json")), splits)
    basis = history.month_end_average(date(2024, 3, 15), 2, closes, counts, splits, "x")
    # January's count is the 2024-01-28 balance sheet, February's the 2024-02-16 cover page.
    expected = (nvda_close("2024-01-31") * 10 * 2464000000 + nvda_close("2024-02-29") * 10 * 2500000000) / 2
    assert basis["value"] == expected.quantize(Decimal("1"))


def test_ftse_ir_daily_average_over_the_prior_24_months(unified):
    basis = screen(unified, "AAPL", "average_24m_daily").market_cap_basis
    window = basis["window"]
    assert window["frequency"] == "daily"
    assert window["start"] == date(2024, 12, 17)
    assert window["last"] == date(2026, 12, 16)  # the screening day's close is not in the window
    closes = load("price_history_aapl.json")["closes"]
    assert window["points"] == sum(1 for d in closes if "2024-12-17" <= d < SCREENING_DATE.isoformat())


def test_a_missing_price_history_leaves_market_cap_unknown_not_today_s(unified, monkeypatch):
    monkeypatch.setattr(RecordedPrices, "get_price_history", lambda *args: ({}, []))
    # sp_djim: the market-cap method alone decides.
    result = screen(unified, "NVDA", "statement_date", "sp_djim", fail_on_insufficient_data=False)
    assert result.market_cap_basis["value"] is None
    assert result.status == "insufficient_data"
    assert result.methodologies["market_cap_method"]["status"] == "insufficient_data"
    assert result.methodologies["total_assets_method"]["status"] != "insufficient_data"
    assert "market_cap" in result.missing_inputs
    assert "no close on 2026-10-25" in result.unknown_inputs[0]["reason"]
    with pytest.raises(UpstreamDataError, match="market_cap"):
        screen(unified, "NVDA", "statement_date", "sp_djim")


def test_a_multi_class_average_is_unknown(unified):
    result = screen(unified, "GOOGL", "average_36m_month_end", fail_on_insufficient_data=False)
    assert result.market_cap_basis["value"] is None
    assert "per-class share counts" in result.market_cap_basis["unknown_reason"]


def test_multi_class_shares_are_in_the_screened_class_s_units():
    classes = [("A", Decimal("2")), ("B", Decimal("3000"))]
    weights = {"A": Decimal("1500"), "B": Decimal("1")}
    assert history.screened_class_equivalent(classes, weights, "B") == Decimal("6000")
    assert history.screened_class_equivalent(classes, weights, "A") == Decimal("4")


def test_a_provider_without_history_gives_an_unknown_market_cap():
    from test_ruling_variants import Stub

    class NoHistory(Stub):
        market_cap_for = None

    result = ScreenEngine(NoHistory(), rulings={"market_cap_date": "statement_date"}).screen(
        "TEST", fail_on_insufficient_data=False)
    assert result.market_cap_basis["value"] is None
    assert result.methodologies["market_cap_method"]["status"] == "insufficient_data"


def test_todays_market_cap_has_no_official_source(unified):
    result = screen(unified, "NVDA", "provider_current", fail_on_insufficient_data=False)
    assert result.market_cap_basis["value"] is None
    assert "no official source publishes a price" in result.report


D, FILED = date(2026, 9, 30), date(2026, 10, 25)
OLD = history.ShareCount(date(2026, 6, 30), Decimal("100"), date(2026, 7, 25), "x")


def _count(shares):
    return history.ShareCount(D, Decimal(shares), FILED, "x")


def _closes(*pairs):
    return {date(2026, month, day): Decimal(price) for month, day, price in pairs}


@pytest.mark.parametrize("shares, closes", [
    (1000, _closes((9, 30, 50), (10, 28, 52))),  # no move like a split up to the filing
    (102, _closes((9, 30, 50), (10, 15, 5), (10, 28, 5))),  # a split, but the count was not restated for it
    (102, _closes((9, 30, 50))),  # nothing seen after, and a steady count
])
def test_a_price_and_count_on_one_basis_are_used(shares, closes):
    history.check_same_basis(_count(shares), [OLD, _count(shares)], D, closes)


@pytest.mark.parametrize("shares, closes", [
    (1000, _closes((9, 30, 50), (10, 15, 5), (10, 28, 5))),  # restated ten for one, price is not
    (1000, _closes((9, 30, 50))),  # cannot be ruled out
])
def test_a_count_that_a_split_may_have_restated_is_refused(shares, closes):
    with pytest.raises(history.Unknown, match="cannot be ruled out"):
        history.check_same_basis(_count(shares), [OLD, _count(shares)], D, closes)


def test_a_split_between_the_count_and_the_price_is_refused():
    with pytest.raises(history.Unknown, match="as a share split would"):
        history.check_same_basis(OLD, [OLD], D, _closes((6, 30, 50), (8, 1, 25), (9, 30, 26)))


MOVED = _closes((6, 30, 50), (8, 1, 35), (9, 30, 36))


def _later(shares, day=date(2026, 11, 2)):
    return history.ShareCount(day, Decimal(shares), day, "x")


def test_a_large_move_with_a_steady_count_after_it_is_no_split():
    history.check_same_basis(OLD, [OLD, _later(98)], D, MOVED)


@pytest.mark.parametrize("later", [
    _later(125),  # five for four
    _later(80),  # four for five, reverse
    _later(100, date(2026, 9, 1)),  # before the price's day
    _later(100, date(2027, 3, 1)),  # too long after to say
])
def test_a_large_move_without_a_steady_count_after_it_is_refused(later):
    with pytest.raises(history.Unknown, match="as a share split would"):
        history.check_same_basis(OLD, [OLD, later], D, MOVED)


def test_the_first_count_after_the_price_decides():
    with pytest.raises(history.Unknown, match="as a share split would"):
        history.check_same_basis(OLD, [OLD, _later(200), _later(100, date(2026, 12, 1))], D, MOVED)


def test_a_price_before_the_move_needs_a_steady_count_from_before_it():
    closes = _closes((8, 1, 50), (9, 15, 35), (10, 28, 36))
    history.check_same_basis(_count(101), [OLD, _count(101)], date(2026, 8, 1), closes)
    with pytest.raises(history.Unknown, match="as a share split would"):  # a later count says nothing of it
        history.check_same_basis(_count(140), [OLD, _count(140), _later(140)], date(2026, 8, 1), closes)


def test_an_older_price_with_a_split_before_the_count_is_refused():
    with pytest.raises(history.Unknown, match="as a share split would"):
        history.check_same_basis(_count(1000), [OLD, _count(1000)], date(2026, 8, 1),
                                 _closes((8, 1, 50), (9, 1, 5), (10, 28, 5)))


def test_an_older_price_needs_a_steady_count_from_before_it():
    old_price, after = date(2026, 8, 1), history.ShareCount(date(2026, 8, 20), Decimal(1000), FILED, "x")
    history.check_same_basis(_count(101), [OLD, _count(101)], old_price, _closes((8, 1, 50)))
    with pytest.raises(history.Unknown, match="cannot be ruled out"):
        history.check_same_basis(_count(1000), [OLD, after, _count(1000)], old_price, _closes((8, 1, 50)))


def test_a_split_before_the_first_known_price_cannot_be_ruled_out():
    with pytest.raises(history.Unknown, match="no price on or before 2026-06-30"):
        history.check_same_basis(OLD, [OLD], D, _closes((9, 30, 25)))
    history.check_same_basis(OLD, [OLD], D, _closes((6, 1, 24), (9, 30, 25)))


def test_the_owner_default_takes_the_statement_date():
    assert load_rulebook()["profiles"]["owner_default"]["rulings"]["market_cap_date"] == "statement_date"


@pytest.mark.parametrize("variant", ["average_12m", "average_24m", "average_36m"])
def test_averages_whose_definition_is_not_known_stay_unsupported(variant):
    assert load_rulebook()["decision_points"]["market_cap_date"]["variants"][variant]["unsupported"]


def _googl_period_filing(class_c_member):
    from sharia_screener.datasources.sec_filing_source import BALANCE_SHEET_SHARES, CLASS_AXIS, Fact, Filing
    counts = {"us-gaap:CommonClassAMember": 5888, "us-gaap:CommonClassBMember": 828, class_c_member: 5578}
    facts = [Fact(BALANCE_SHEET_SHARES, Decimal(v) * 1000000, "shares", None, "2026-09-30", ((CLASS_AXIS, m),))
             for m, v in counts.items()]
    return Filing("0001652044", "0001652044-26-000084", "10-Q", "2026-09-30", "", tuple(facts))


@pytest.mark.parametrize("class_c, expected", [
    ("goog:CapitalClassCMember", Decimal("12294000000")),
    ("us-gaap:CommonClassCMember", Decimal("12294000000")),  # the 10-Q's name for class C, a cited alias
    ("goog:ClassCMember", None),  # looks like class C, but no filing on file says so
])
def test_multi_class_statement_date_count_comes_from_that_period_s_filing(class_c, expected):
    from sharia_screener.datasources.market_cap_source import MarketCapSource

    class Filings:
        def filing_for_period(self, ticker, report_date):
            assert report_date == "2026-09-30"
            return _googl_period_filing(class_c), "2026-10-29"

    source = MarketCapSource(None, Filings(), None)
    if expected is None:
        with pytest.raises(history.Unknown, match="goog:ClassCMember"):
            source._class_equivalent_count("GOOGL", date(2026, 9, 30))
        return
    count = source._class_equivalent_count("GOOGL", date(2026, 9, 30))
    assert (count.day, count.shares, count.filed) == (date(2026, 9, 30), expected, date(2026, 10, 29))


def test_a_multi_class_company_s_count_comes_with_the_one_a_filing_earlier():
    from dataclasses import replace
    from sharia_screener.datasources.market_cap_source import MarketCapSource

    quarters = {"2026-06-30": "2026-07-30", "2026-09-30": "2026-10-29"}

    class Filings:
        def filing_for_period(self, ticker, report_date):
            filing = _googl_period_filing("goog:CapitalClassCMember")
            facts = tuple(replace(f, end=report_date) for f in filing.facts)
            return replace(filing, report_date=report_date, facts=facts), quarters[report_date]

        def filing_before(self, ticker, day):
            return self.filing_for_period(ticker, "2026-06-30")

    detail = type("Detail", (), {"normalized": Decimal("1"), "classes": ("A",), "problem": None})
    financials = type("Financials", (), {"share_classes": detail})
    counts = MarketCapSource(None, Filings(), None)._counts("GOOGL", financials, date(2026, 9, 30))
    assert [c.day for c in counts] == [date(2026, 6, 30), date(2026, 9, 30)]
