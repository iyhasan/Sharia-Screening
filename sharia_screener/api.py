from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Mapping, Optional

from sharia_screener.exceptions import ValidationError
from sharia_screener.models import ScreeningResult
from sharia_screener.providers.base import DataProvider
from sharia_screener.screening import ScreenEngine, validate_shares_held


def normalize_holdings(holdings: Mapping[str, object]) -> dict[str, Decimal]:
    """Holdings keyed by upper-case ticker, each a finite, non-negative share count."""
    normalized: dict[str, Decimal] = {}
    for key, value in holdings.items():
        if not isinstance(key, str) or not key.strip():
            raise ValidationError(f"Holdings key {key!r} is not a ticker")
        ticker = key.strip().upper()
        if ticker in normalized:
            raise ValidationError(f"Holdings give {ticker} more than once (keys differ only in case or spaces)")
        normalized[ticker] = validate_shares_held(value, ticker)
    return normalized


def screen_ticker(
    ticker: str,
    provider: DataProvider,
    *,
    shares_held: Optional[Decimal] = None,
    fail_on_insufficient_data: bool = True,
    profile: Optional[str] = None,
    rulings: Optional[Mapping[str, str]] = None,
    company_reviews: Optional[Mapping[str, dict]] = None,
) -> ScreeningResult:
    """Screen a single ticker using the provided data provider.

    profile names a rulings profile (default owner_default); rulings maps decision
    points to variant names that replace the profile's choice. company_reviews maps SEC
    CIKs to your own readings of single companies (docs/COMPANY-REVIEWS.md)."""
    engine = ScreenEngine(provider=provider, profile=profile, rulings=rulings, company_reviews=company_reviews)
    return engine.screen(
        ticker,
        shares_held=shares_held,
        fail_on_insufficient_data=fail_on_insufficient_data,
    )


def screen_many(
    tickers: Iterable[str],
    provider: DataProvider,
    *,
    holdings: Optional[Mapping[str, Decimal]] = None,
    fail_on_insufficient_data: bool = True,
    profile: Optional[str] = None,
    rulings: Optional[Mapping[str, str]] = None,
    company_reviews: Optional[Mapping[str, dict]] = None,
) -> list[ScreeningResult]:
    """Screen multiple tickers using a shared provider, under one profile and overrides."""
    engine = ScreenEngine(provider=provider, profile=profile, rulings=rulings, company_reviews=company_reviews)
    results: list[ScreeningResult] = []
    # Checked before any ticker is screened, so bad input stops the batch at once.
    holdings = normalize_holdings(holdings or {})
    for ticker in tickers:
        shares = holdings.get(ticker.upper())
        results.append(
            engine.screen(
                ticker,
                shares_held=shares,
                fail_on_insufficient_data=fail_on_insufficient_data,
            )
        )
    return results
