from decimal import Decimal

from sharia_screener.datasources.sec_filing_source import (
    BALANCE_SHEET_SHARES, CLASS_AXIS, Fact, Filing, balance_sheet_classes,
)
from sharia_screener.datasources.share_classes import _issuers, issuer_classes, with_listed_classes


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
