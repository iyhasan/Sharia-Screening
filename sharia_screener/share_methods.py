"""Purification per share under both share-count methods (owner ruling 2026-12-17).

equal_weight counts every share once, all classes summed; normalized weights each
class by its economic rights. Market cap is the provider's company-wide figure under
both: a price times either count would value every class at the screened class's price.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_UP
from typing import Optional

from sharia_screener.models import Financials

MARKET_CAP_BASIS = "company-wide market cap from the provider, the same under both methods"
_CENT = Decimal("0.0001")


def wash_amounts(npi: Decimal, weight: Decimal, shares: Decimal, shares_held: Optional[Decimal]):
    """Amount to give away per share and for the holding.

    Each is rounded once from the exact figure, and up: rounding the per-share amount
    first scaled its error by the holding, and an amount owed must never be shown as
    less than it is (a positive amount never rounds to 0).
    """
    per_share = (npi * weight / shares).quantize(_CENT, rounding=ROUND_UP)
    held = None if shares_held is None else (npi * weight * shares_held / shares).quantize(_CENT, rounding=ROUND_UP)
    return per_share, held


def share_count_methods(financials: Financials, wash_applies: bool, shares_held: Optional[Decimal]) -> dict:
    npi = financials.non_permissible_income
    equal = {"shares": financials.outstanding_shares, "wash_amount_per_share": None, "investor_wash_amount": None}
    if wash_applies:
        equal["wash_amount_per_share"], equal["investor_wash_amount"] = wash_amounts(
            npi, Decimal("1"), financials.outstanding_shares, shares_held)

    detail = financials.share_classes
    normalized = {"shares": None, "share_class": None, "class_weight": None,
                  "wash_amount_per_share": None, "investor_wash_amount": None, "unknown_reason": None}
    if detail is None:
        normalized["unknown_reason"] = "the data provider gives no per-class share counts"
    elif detail.normalized is None:
        normalized["unknown_reason"] = detail.problem
    else:
        normalized.update(shares=detail.normalized, share_class=detail.screened_class,
                          class_weight=detail.screened_weight)
        if wash_applies:
            normalized["wash_amount_per_share"], normalized["investor_wash_amount"] = wash_amounts(
                npi, detail.screened_weight, detail.normalized, shares_held)
    return {
        "equal_weight": equal,
        "normalized": normalized,
        "classes": [] if detail is None else [
            {"member": c.member, "shares": c.shares, "weight": c.weight} for c in detail.classes],
        "market_cap_basis": MARKET_CAP_BASIS,
    }


def describe(methods: dict) -> str:
    equal, normalized = methods["equal_weight"], methods["normalized"]
    text = f"Shares, equal weight: {equal['shares']}"
    if equal["wash_amount_per_share"] is not None:
        text += f" (wash per share {equal['wash_amount_per_share']})"
    if normalized["shares"] is None:
        return text + f"; normalized: unknown ({normalized['unknown_reason']})"
    text += f"; normalized: {normalized['shares']}"
    if normalized["share_class"]:
        text += f" at weight {normalized['class_weight']} for {normalized['share_class']}"
    if normalized["wash_amount_per_share"] is not None:
        text += f" (wash per share {normalized['wash_amount_per_share']})"
    return text
