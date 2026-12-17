from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError, ValidationError
from sharia_screener.industry import classify_industry, describe, industry_unknown
from sharia_screener.models import ScreeningResult
from sharia_screener.providers.base import DataProvider


AAOIFI_CITATIONS = {
    "sector_exclusion": "AAOIFI §2/1, §3/4/1",
    "debt_ratio": "AAOIFI §3/4/2",
    "deposits_ratio": "AAOIFI §3/4/3",
    "non_perm_income": "AAOIFI §3/4/4",
    "tangible_assets": "AAOIFI §3/1 note, Basis B item 18",
    "data_period": "AAOIFI §3/4/5",
    "purification": "AAOIFI §3/4/6/1–§3/4/6/4",
}

DEFAULT_THRESHOLDS = {
    "debt_to_market_cap": Decimal("0.30"),
    "deposits_to_market_cap": Decimal("0.30"),
    "non_perm_income_pct": Decimal("0.05"),
    "tangible_assets_pct": Decimal("0.3333"),
}

PROHIBITED_KEYWORDS = {
    "alcohol",
    "liquor",
    "brewery",
    "distillery",
    "winery",
    "pork",
    "swine",
    "bacon",
    "ham",
    "gambling",
    "casino",
    "betting",
    "lottery",
    "riba",
    "interest-based lending",
    "conventional banking",
    "bank",
    "banks",
    "financial services",
    "insurance",
    "mortgage",
    "credit card",
    "payday",
    "adult entertainment",
    "pornography",
    "tobacco",
    "weapons",
    "arms",
    "defense",
}

ALLOWED_KEYWORDS = {
    "islamic bank",
    "islamic banking",
    "sharia compliant",
    "shariah compliant",
    "islamic finance",
}

# Whole words only, so "ham" no longer hits "Graham". The optional suffixes keep
# inflections that substring matching caught ("casinos", "banking", "alcoholic");
# every match here was also a substring match, so this only narrows matching.
_KEYWORD_SUFFIX = r"(?:s|es|ing|ers?|ic)?"

# "Non-alcoholic" and "alcohol-free" deny the keyword, so they do not hit it. Only
# these keywords: "non-bank lender" is still a lender and must keep hitting "bank".
_NEGATABLE_KEYWORDS = {"alcohol"}


def _keyword_pattern(keyword: str) -> str:
    pattern = rf"\b{re.escape(keyword)}{_KEYWORD_SUFFIX}\b"
    if keyword in _NEGATABLE_KEYWORDS:
        pattern = rf"(?<!\bnon-)(?<!\bnon ){pattern}(?![ -]free\b)"
    return pattern


def matches_keyword(text: str, keywords) -> bool:
    text = text.lower()
    return any(re.search(_keyword_pattern(keyword.lower()), text) for keyword in keywords)


class ScreenEngine:
    def __init__(self, provider: DataProvider, thresholds: Optional[dict] = None):
        self.provider = provider
        self.thresholds = {**DEFAULT_THRESHOLDS, **(thresholds or {})}

    def _exact_ratio(self, numerator: Decimal, denominator: Decimal) -> Optional[Decimal]:
        try:
            if denominator == 0:
                return None
            return numerator / denominator
        except (InvalidOperation, ZeroDivisionError):
            return None

    def _round_ratio(self, ratio: Optional[Decimal]) -> Optional[Decimal]:
        if ratio is None:
            return None
        return ratio.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    def _ratio(self, numerator: Decimal, denominator: Decimal) -> Optional[Decimal]:
        return self._round_ratio(self._exact_ratio(numerator, denominator))

    def _pct(self, numerator: Decimal, denominator: Decimal) -> Optional[Decimal]:
        ratio = self._ratio(numerator, denominator)
        if ratio is None:
            return None
        return (ratio * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def _invalid_financials(self, financials) -> list[str]:
        amounts = {
            name: getattr(financials, name)
            for name in (
                "market_cap",
                "interest_bearing_debt",
                "interest_bearing_deposits",
                "total_income",
                "non_permissible_income",
                "total_assets",
                "tangible_assets",
                "outstanding_shares",
            )
        }
        problems = [f"{name} is not finite" for name, value in amounts.items() if not value.is_finite()]
        if problems:
            return problems
        problems = [f"{name} is negative" for name, value in amounts.items() if value < 0]
        for name in ("market_cap", "total_assets", "total_income", "outstanding_shares"):
            if amounts[name] == 0:
                problems.append(f"{name} is zero")
        if amounts["tangible_assets"] > amounts["total_assets"]:
            problems.append("tangible_assets exceed total_assets")
        if amounts["non_permissible_income"] > amounts["total_income"]:
            problems.append("non_permissible_income exceeds total_income")
        return problems

    def _report(self, result: ScreeningResult) -> str:
        if result.status == "insufficient_data":
            return f"{result.ticker}: insufficient data to evaluate."
        verdict = "compliant" if result.compliant else "non-compliant"
        lines = [f"{result.ticker}: {verdict}."]
        if result.reason_codes:
            lines.append("Reasons: " + ", ".join(result.reason_codes))
        ratios = result.ratios
        lines.append(
            "Ratios: debt/market_cap={d}, deposits/market_cap={dep}, non_perm_income%={npi}, tangible_assets%={ta}".format(
                d=ratios.get("debt_to_market_cap"),
                dep=ratios.get("interest_deposits_to_market_cap"),
                npi=ratios.get("non_permissible_income_pct"),
                ta=ratios.get("tangible_assets_pct"),
            )
        )
        if result.methodologies:
            book = result.methodologies.get("aaoifi_book_method", {})
            market = result.methodologies.get("market_cap_method", {})
            lines.append(
                f"Methodologies: aaoifi_book_method={book.get('compliant')}, market_cap_method={market.get('compliant')}"
            )
        if result.wash_percentage is not None:
            lines.append(f"Wash %: {result.wash_percentage}")
        if result.wash_amount_per_share is not None:
            lines.append(f"Wash per share: {result.wash_amount_per_share}")
        if result.investor_wash_amount is not None:
            lines.append(f"Investor wash amount: {result.investor_wash_amount}")
        if result.estimation_notes:
            lines.append("Estimates: " + "; ".join(result.estimation_notes))
        return " ".join(lines)

    def _insufficient_data_result(
        self,
        ticker: str,
        reason: str,
        estimation_notes: Optional[list[str]] = None,
        missing_inputs: Optional[list[str]] = None,
        detail: str = "",
        *,
        citation: str = AAOIFI_CITATIONS["data_period"],
        industry_matches: Optional[list[dict]] = None,
        review_flags: Optional[list[str]] = None,
    ) -> ScreeningResult:
        report = f"{ticker}: insufficient data to evaluate."
        if missing_inputs:
            report += " Missing: " + ", ".join(missing_inputs) + "."
        if detail:
            report += f" {detail}"
        if industry_matches:
            report += " Industry table: " + "; ".join(describe(m) for m in industry_matches) + "."
        return ScreeningResult(
            ticker=ticker,
            compliant=False,
            status="insufficient_data",
            reason_codes=[reason],
            ratios={
                "debt_to_market_cap": None,
                "interest_deposits_to_market_cap": None,
                "non_permissible_income_pct": None,
                "tangible_assets_pct": None,
            },
            wash_percentage=None,
            wash_amount_per_share=None,
            citations=[citation],
            report=report,
            estimation_notes=estimation_notes or [],
            missing_inputs=missing_inputs or [],
            industry_matches=industry_matches or [],
            review_flags=review_flags or [],
        )

    def _fetch_failure(self, ticker: str, exc, fail_on_insufficient_data: bool, **context) -> ScreeningResult:
        if fail_on_insufficient_data:
            raise exc
        if exc.missing_inputs:
            reason = "missing_required_data"
        elif isinstance(exc, UpstreamDataError):
            reason = "data_source_error"
        else:
            reason = "invalid_source_data"
        return self._insufficient_data_result(
            ticker, reason, missing_inputs=exc.missing_inputs, detail=str(exc), **context
        )

    def screen(
        self,
        ticker: str,
        shares_held: Optional[Decimal] = None,
        *,
        fail_on_insufficient_data: bool = True,
    ) -> ScreeningResult:
        ticker = ticker.upper()
        # A source failure is a data gap, not a verdict: ConfigurationError is not caught,
        # since a bad setup fails every ticker and must stop the run.
        # The sector screen needs only the profile, so it runs before the financials are
        # fetched: a prohibited business is excluded even when its financials are missing.
        try:
            profile = self.provider.get_company_profile(ticker)
        except (UpstreamDataError, ValidationError) as exc:
            return self._fetch_failure(ticker, exc, fail_on_insufficient_data)
        if not profile:
            if fail_on_insufficient_data:
                raise UpstreamDataError(f"Missing profile data for {ticker}")
            return self._insufficient_data_result(ticker, "missing_required_data")

        # Sector/activity exclusions
        # The data supplier has said these activities are prohibited, so each one
        # excludes on its own: it need not match a keyword, and no allowed phrase lifts it.
        declared = [a.strip() for a in profile.prohibited_activities or [] if a and a.strip()]
        profile_text = " ".join([
            profile.name.lower(),
            profile.sector.lower(),
            profile.industry.lower(),
        ])
        # An allowed phrase exempts only its own words ("islamic bank" covers "bank");
        # it must not cancel another prohibited label such as "casinos".
        for phrase in ALLOWED_KEYWORDS:
            profile_text = re.sub(rf"\b{re.escape(phrase)}{_KEYWORD_SUFFIX}\b", " ", profile_text)
        # While the table's entries are only proposed it may make the screen stricter,
        # never looser: a prohibited entry excludes, but nothing in it lifts a keyword hit.
        industry_matches = classify_industry(profile)
        table_hits = [m for m in industry_matches if m["classification"] == "prohibited"]
        # How mixed and unmapped industries affect the verdict awaits the owner's
        # ruling (Methodology Rule "Prohibited activity exclusion"), so they only flag.
        review_flags = []
        if any(m["classification"] == "mixed" for m in industry_matches):
            review_flags.append("industry_needs_revenue_check")
        if any(m["classification"] == "unmapped" for m in industry_matches):
            review_flags.append("industry_unmapped")
        industry_note = " Industry table: " + "; ".join(describe(m) for m in industry_matches) + "."

        if declared or table_hits or matches_keyword(profile_text, PROHIBITED_KEYWORDS):
            result = ScreeningResult(
                ticker=ticker,
                compliant=False,
                status="non_compliant",
                reason_codes=["prohibited_activity"],
                ratios={
                    "debt_to_market_cap": None,
                    "interest_deposits_to_market_cap": None,
                    "non_permissible_income_pct": None,
                    "tangible_assets_pct": None,
                },
                wash_percentage=None,
                wash_amount_per_share=None,
                citations=[AAOIFI_CITATIONS["sector_exclusion"]],
                report="",
                estimation_notes=[],
                industry_matches=industry_matches,
                review_flags=review_flags,
            )
            result.report = self._report(result) + industry_note
            if declared:
                result.report += " Declared prohibited activities: " + ", ".join(declared)
            return result

        industry = {"industry_matches": industry_matches, "review_flags": review_flags}
        # Owner ruling 2026-12-17: without an industry the sector screen cannot pass.
        unknown = industry_unknown(industry_matches)
        if unknown:
            if fail_on_insufficient_data:
                raise UpstreamDataError(
                    f"Industry of {ticker} is unknown ({unknown}); the sector screen cannot pass",
                    missing_inputs=["industry"],
                )
            return self._insufficient_data_result(
                ticker,
                "industry_unknown",
                missing_inputs=["industry"],
                detail=f"Industry unknown: {unknown}; the sector screen cannot pass.",
                citation=AAOIFI_CITATIONS["sector_exclusion"],
                **industry,
            )

        try:
            financials = self.provider.get_financials(ticker)
        except (UpstreamDataError, ValidationError) as exc:
            return self._fetch_failure(ticker, exc, fail_on_insufficient_data, **industry)
        if not financials:
            if fail_on_insufficient_data:
                raise UpstreamDataError(f"Missing financial data for {ticker}")
            return self._insufficient_data_result(ticker, "missing_required_data", **industry)

        problems = self._invalid_financials(financials)
        if problems:
            if fail_on_insufficient_data:
                raise ValidationError(f"Invalid financial data for {ticker}: {'; '.join(problems)}")
            return self._insufficient_data_result(
                ticker,
                "invalid_financial_data",
                estimation_notes=getattr(financials, "estimation_notes", []),
                detail="Invalid: " + "; ".join(problems) + ".",
                **industry,
            )

        # Compare unrounded ratios: rounding first would let 0.30004 pass the 30% limit.
        debt_ratio_market = self._exact_ratio(
            financials.interest_bearing_debt, financials.market_cap
        )
        debt_ratio_assets = self._exact_ratio(
            financials.interest_bearing_debt, financials.total_assets
        )
        deposits_ratio_market = self._exact_ratio(
            financials.interest_bearing_deposits, financials.market_cap
        )
        deposits_ratio_assets = self._exact_ratio(
            financials.interest_bearing_deposits, financials.total_assets
        )
        non_perm_income_ratio = self._exact_ratio(
            financials.non_permissible_income, financials.total_income
        )
        tangible_assets_ratio_assets = self._exact_ratio(
            financials.tangible_assets, financials.total_assets
        )
        ratios = {
            "debt_to_market_cap": self._round_ratio(debt_ratio_market),
            "interest_deposits_to_market_cap": self._round_ratio(deposits_ratio_market),
            "debt_to_total_assets": self._round_ratio(debt_ratio_assets),
            "interest_deposits_to_total_assets": self._round_ratio(deposits_ratio_assets),
            "non_permissible_income_pct": self._pct(
                financials.non_permissible_income, financials.total_income
            ),
            "tangible_assets_pct": self._pct(financials.tangible_assets, financials.total_assets),
        }

        reason_codes = []
        citations = [
            AAOIFI_CITATIONS["debt_ratio"],
            AAOIFI_CITATIONS["deposits_ratio"],
            AAOIFI_CITATIONS["non_perm_income"],
            AAOIFI_CITATIONS["tangible_assets"],
        ]

        if (
            debt_ratio_market is None
            or debt_ratio_assets is None
            or deposits_ratio_market is None
            or deposits_ratio_assets is None
            or non_perm_income_ratio is None
            or tangible_assets_ratio_assets is None
        ):
            if fail_on_insufficient_data:
                raise ValidationError(f"Invalid ratio calculation for {ticker}")
            return self._insufficient_data_result(
                ticker,
                "invalid_ratio_calculation",
                estimation_notes=getattr(financials, "estimation_notes", []),
                **industry,
            )

        # Book-value (total assets) compliance used as primary verdict
        compliant = True
        if debt_ratio_assets > self.thresholds["debt_to_market_cap"]:
            compliant = False
            reason_codes.append("debt_ratio_exceeded")
        if deposits_ratio_assets > self.thresholds["deposits_to_market_cap"]:
            compliant = False
            reason_codes.append("deposit_ratio_exceeded")
        if non_perm_income_ratio > self.thresholds["non_perm_income_pct"]:
            compliant = False
            reason_codes.append("non_permissible_income_exceeded")
        if tangible_assets_ratio_assets < self.thresholds["tangible_assets_pct"]:
            compliant = False
            reason_codes.append("tangible_assets_below_threshold")

        wash_percentage = None
        wash_amount_per_share = None
        investor_wash = None

        if compliant and financials.non_permissible_income > 0 and financials.total_income > 0:
            wash_percentage = self._pct(
                financials.non_permissible_income, financials.total_income
            )
            if financials.outstanding_shares > 0:
                wash_amount_per_share = (
                    financials.non_permissible_income / financials.outstanding_shares
                ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                if shares_held is not None:
                    investor_wash = (wash_amount_per_share * shares_held).quantize(
                        Decimal("0.0001"), rounding=ROUND_HALF_UP
                    )

        def evaluate_method(debt_ratio, deposits_ratio, tangible_ratio):
            codes = []
            ok = True
            if debt_ratio > self.thresholds["debt_to_market_cap"]:
                ok = False
                codes.append("debt_ratio_exceeded")
            if deposits_ratio > self.thresholds["deposits_to_market_cap"]:
                ok = False
                codes.append("deposit_ratio_exceeded")
            if non_perm_income_ratio > self.thresholds["non_perm_income_pct"]:
                ok = False
                codes.append("non_permissible_income_exceeded")
            if tangible_ratio < self.thresholds["tangible_assets_pct"]:
                ok = False
                codes.append("tangible_assets_below_threshold")
            return ok, codes

        book_ok, book_codes = evaluate_method(
            debt_ratio_assets, deposits_ratio_assets, tangible_assets_ratio_assets
        )
        market_ok, market_codes = evaluate_method(
            debt_ratio_market, deposits_ratio_market, tangible_assets_ratio_assets
        )

        methodologies = {
            "aaoifi_book_method": {
                "compliant": book_ok,
                "status": "compliant" if book_ok else "non_compliant",
                "reason_codes": book_codes,
                "ratios": {
                    "debt_to_total_assets": ratios.get("debt_to_total_assets"),
                    "interest_deposits_to_total_assets": ratios.get("interest_deposits_to_total_assets"),
                    "non_permissible_income_pct": ratios.get("non_permissible_income_pct"),
                    "tangible_assets_pct": ratios.get("tangible_assets_pct"),
                },
            },
            "market_cap_method": {
                "compliant": market_ok,
                "status": "compliant" if market_ok else "non_compliant",
                "reason_codes": market_codes,
                "ratios": {
                    "debt_to_market_cap": ratios.get("debt_to_market_cap"),
                    "interest_deposits_to_market_cap": ratios.get("interest_deposits_to_market_cap"),
                    "non_permissible_income_pct": ratios.get("non_permissible_income_pct"),
                    "tangible_assets_pct": ratios.get("tangible_assets_pct"),
                },
            },
        }

        compliant = book_ok
        reason_codes = book_codes

        result = ScreeningResult(
            ticker=ticker,
            compliant=compliant,
            status="compliant" if compliant else "non_compliant",
            reason_codes=reason_codes,
            ratios=ratios,
            wash_percentage=wash_percentage,
            wash_amount_per_share=wash_amount_per_share,
            citations=citations + [AAOIFI_CITATIONS["purification"]],
            report="",
            investor_wash_amount=investor_wash,
            estimation_notes=getattr(financials, "estimation_notes", []),
            methodologies=methodologies,
            industry_matches=industry_matches,
            review_flags=review_flags,
        )
        result.report = self._report(result) + industry_note
        return result
