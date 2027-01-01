from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from sharia_screener.datasources.sec_filing_source import (
    BALANCE_SHEET_SHARES, CLASS_AXIS, Fact, Filing, balance_sheet_classes,
)
from sharia_screener.datasources.share_classes import _issuers, equal_classes, issuer_classes, with_listed_classes


def test_every_issuer_has_positive_weights_and_a_cited_filing():
    for issuer in _issuers().values():
        assert issuer.weights and all(w > 0 for w in issuer.weights.values())
        assert min(issuer.weights.values()) == 1  # in units of the class with the smallest rights
        assert set(issuer.tickers.values()) <= set(issuer.weights)
        assert not issuer.not_classes & set(issuer.weights)
        assert issuer.accession and issuer.source
        assert set(issuer.aliases.values()) <= set(issuer.weights)
        assert not set(issuer.aliases) & (set(issuer.weights) | issuer.not_classes)


def test_berkshire_class_b_has_one_fifteen_hundredth_of_class_a():
    brk = issuer_classes("0001067983")
    assert brk.weights == {"us-gaap:CommonClassAMember": Decimal("1500"), "us-gaap:CommonClassBMember": Decimal("1")}
    assert brk.tickers == {"BRK-A": "us-gaap:CommonClassAMember", "BRK-B": "us-gaap:CommonClassBMember"}


def test_an_issuer_not_listed_has_no_weights():
    assert issuer_classes("0000320193") is None


def _filing(cik, **counts):
    return Filing(cik, "a", "10-Q", "2026-09-30", "", tuple(
        Fact(BALANCE_SHEET_SHARES, Decimal(v), "shares", None, "2026-09-30", ((CLASS_AXIS, m.replace("_", ":")),))
        for m, v in counts.items()))


def test_an_alias_is_read_as_the_listed_class_for_its_own_issuer_only():
    googl, meta = issuer_classes("0001652044"), issuer_classes("0001326801")
    counts, _ = balance_sheet_classes(with_listed_classes(_filing(googl.cik, **{"us-gaap_CommonClassCMember": 5}), googl))
    assert counts == {"goog:CapitalClassCMember": Decimal("5")}
    counts, _ = balance_sheet_classes(with_listed_classes(_filing(meta.cik, **{"us-gaap_CommonClassCMember": 5}), meta))
    assert counts == {"us-gaap:CommonClassCMember": Decimal("5")}


def test_an_alias_beside_a_different_count_for_the_class_gives_no_count():
    googl = issuer_classes("0001652044")
    filing = _filing(googl.cik, **{"us-gaap_CommonClassCMember": 5, "goog_CapitalClassCMember": 6})
    counts, problem = balance_sheet_classes(with_listed_classes(filing, googl))
    assert counts == {} and "differing counts" in problem


A, B = "us-gaap:CommonClassAMember", "us-gaap:CommonClassBMember"


def _annual(cover, average, earnings=("2.00",), start=None, end=None):
    def of(concept, day, counts):
        return [Fact(concept, Decimal(v), "shares", None, day, ((CLASS_AXIS, m),)) for m, v in counts.items()]
    facts = of("dei:EntityCommonStockSharesOutstanding", "2026-02-01", cover)
    facts += of(BALANCE_SHEET_SHARES, "2024-12-31", start or {}) + of(BALANCE_SHEET_SHARES, "2025-12-31", end or {})
    facts.append(Fact("us-gaap:WeightedAverageNumberOfSharesOutstandingBasic", Decimal(average), "shares",
                      "2025-01-01", "2025-12-31", ()))
    facts += [Fact("us-gaap:EarningsPerShareBasic", Decimal(e), "USD", "2025-01-01", "2025-12-31", ((CLASS_AXIS, m),))
              for e, m in zip(earnings, (A, B))]
    return Filing("1", "acc", "10-K", "2025-12-31", "", tuple(facts))


@pytest.mark.parametrize("filing, equal", [
    (_annual({A: 60, B: 40}, 99), True),
    (_annual({A: 60, B: 40}, 61), False),  # only class A has a right to the profit
    (_annual({A: 60, B: 40}, 80), False),  # fits neither
    (_annual({A: 60, B: 40}, 99, ("2.00", "1.80")), False),  # each class earns its own amount
    (_annual({A: 95, B: 5}, 98), False),  # too close to class A alone to tell
    (_annual({A: 95, B: 5}, 98, start={A: 92, B: 5}, end={A: 94, B: 5}), True),  # class A never had 98
    (_annual({A: 60, "us-gaap:PreferredStockMember": 40}, 99), False),
    (_annual({A: 100}, 100), False),
])
def test_classes_are_equal_only_when_one_earnings_per_share_covers_them_all(filing, equal):
    found = equal_classes(filing, "X")
    assert (found is not None) == equal
    if equal:
        assert set(found.weights.values()) == {1} and "earnings per share" in found.source


def _with_averages(filing, **by_class):
    average = next(f for f in filing.facts if "WeightedAverage" in f.concept)
    return replace(filing, facts=filing.facts + tuple(
        replace(average, value=Decimal(v), dimensions=((CLASS_AXIS, {"a": A, "b": B}[m]),)) for m, v in by_class.items()))


def test_class_averages_that_add_up_to_the_one_average_show_who_shares_the_profit():
    unclear = _annual({A: 94, B: 7}, 102)
    assert equal_classes(unclear, "X") is None
    assert equal_classes(_with_averages(unclear, a=95, b=7), "X")
    assert equal_classes(_with_averages(unclear, a=95, b=9), "X") is None
    assert equal_classes(_with_averages(unclear, a=102), "X") is None  # only class A is in the average


def test_a_cover_count_given_twice_is_one_count():
    filing = _annual({A: 60, B: 40}, 99)
    assert equal_classes(replace(filing, facts=filing.facts + filing.facts[:2]), "X")
    assert equal_classes(replace(filing, facts=filing.facts + (replace(filing.facts[0], value=Decimal(61)),)), "X") is None


def test_equal_classes_fall_back_to_the_cover_page_before_the_day():
    from sharia_screener import market_cap_history as history
    from sharia_screener.datasources.market_cap_source import MarketCapSource
    annual = _annual({A: 60, B: 40}, 99)

    class Filings:
        def latest_annual_filing(self, ticker):
            return annual

        def filing_for_period(self, ticker, day):
            return _filing("1", **{"us-gaap_CommonClassAMember": 61}), "2026-04-30"

        def filing_before(self, ticker, day):
            return annual, "2026-02-10"
    source = MarketCapSource(None, Filings(), None)
    count = source._class_equivalent_count("X", date(2026, 9, 30))
    assert (count.shares, count.day) == (100, date(2026, 2, 1))  # class A alone is never taken for the whole
    with pytest.raises(history.Unknown, match="every class"):
        source._class_equivalent_count("X", date(2026, 1, 31))
