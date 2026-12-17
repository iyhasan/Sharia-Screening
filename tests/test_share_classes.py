from decimal import Decimal

from sharia_screener.datasources.share_classes import _issuers, issuer_classes


def test_every_issuer_has_positive_weights_and_a_cited_filing():
    for issuer in _issuers().values():
        assert issuer.weights and all(w > 0 for w in issuer.weights.values())
        assert min(issuer.weights.values()) == 1  # in units of the class with the smallest rights
        assert set(issuer.tickers.values()) <= set(issuer.weights)
        assert not issuer.not_classes & set(issuer.weights)
        assert issuer.accession and issuer.source


def test_berkshire_class_b_has_one_fifteen_hundredth_of_class_a():
    brk = issuer_classes("0001067983")
    assert brk.weights == {"us-gaap:CommonClassAMember": Decimal("1500"), "us-gaap:CommonClassBMember": Decimal("1")}
    assert brk.tickers == {"BRK-A": "us-gaap:CommonClassAMember", "BRK-B": "us-gaap:CommonClassBMember"}


def test_an_issuer_not_listed_has_no_weights():
    assert issuer_classes("0000320193") is None
