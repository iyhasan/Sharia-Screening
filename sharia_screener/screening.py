from __future__ import annotations

import calendar
import dataclasses
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_UP
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError, ValidationError
from sharia_screener import cited_sales, market_cap_history
from sharia_screener.industry import (
    check_company_reviews, classify_industry, company_review, describe, employer_code,
    industry_unknown, needs_revenue_check,
)
from sharia_screener.models import FigureRange, ScreeningResult
from sharia_screener.providers.base import DataProvider
from sharia_screener.rulings import load_rulebook, resolve
from sharia_screener.share_methods import describe as describe_share_methods, share_count_methods, wash_amounts


AAOIFI_CITATIONS = {
    "sector_exclusion": "AAOIFI §2/1, §3/4/1",
    "debt_ratio": "AAOIFI §3/4/2",
    "deposits_ratio": "AAOIFI §3/4/3",
    "non_perm_income": "AAOIFI §3/4/4",
    "tangible_assets": "AAOIFI §3/1 note, Basis B item 18",
    "data_period": "AAOIFI §3/4/5",
    # §3/4/2 and §3/4/3 state the debt and deposits limits against market capitalisation.
    "market_cap_basis": "AAOIFI §3/4/2, §3/4/3 (market capitalisation)",
    "purification": "AAOIFI §3/4/6/1–§3/4/6/4",
}

# The default profile's choices, kept as names for callers; the rulebook
# (data/rulings.json) is their source and each engine reads its own profile.
_DEFAULT_RULINGS = resolve()
DEFAULT_THRESHOLDS = _DEFAULT_RULINGS.thresholds()
HEADLINE_BASIS = _DEFAULT_RULINGS.value("headline_basis")
MAX_STATEMENT_AGE_MONTHS = _DEFAULT_RULINGS.value("statement_age")

# Which methods decide the headline verdict under each headline_basis variant.
DECIDING_METHODS = {
    "both_must_pass": ("total_assets_method", "market_cap_method"),
    "market_cap_only": ("market_cap_method",),
    "total_assets_only": ("total_assets_method",),
    "either_may_pass": ("total_assets_method", "market_cap_method"),
}
HEADLINE_WORDING = {
    "both_must_pass": "both must pass",
    "market_cap_only": "market_cap_method decides",
    "total_assets_only": "total_assets_method decides",
    "either_may_pass": "debt and deposits each pass under either",
}

FINANCIAL_INPUTS = (
    "market_cap",
    "interest_bearing_debt",
    "interest_bearing_deposits",
    "total_income",
    "non_permissible_income",
    "total_assets",
    "tangible_assets",
    "outstanding_shares",
)

# (screen, numerator, threshold key, is a minimum, reason code when it fails)
SCREENS = (
    ("debt", "interest_bearing_debt", "debt_to_market_cap", False, "debt_ratio_exceeded"),
    ("deposits", "interest_bearing_deposits", "deposits_to_market_cap", False, "deposit_ratio_exceeded"),
    ("non_permissible_income", "non_permissible_income", "non_perm_income_pct", False, "non_permissible_income_exceeded"),
    ("tangible_assets", "tangible_assets", "tangible_assets_pct", True, "tangible_assets_below_threshold"),
)

# The decision point that sets each limit, and the AAOIFI citation it carries when cited.
LIMIT_CITATIONS = (
    ("debt_threshold", "debt_ratio"),
    ("deposits_threshold", "deposits_ratio"),
    ("non_permissible_income_threshold", "non_perm_income"),
    ("tangible_assets_minimum", "tangible_assets"),
)
LIMIT_POINTS = {
    spec["threshold_key"]: point
    for point, spec in load_rulebook()["decision_points"].items()
    if spec["kind"] == "threshold"
}
# SS 21 states debt and deposits against market cap only; the one source read that sets
# 30% of total assets is Albilad's rule 505 (docs/RULINGS.md §3).
TOTAL_ASSETS_CITATION = f"{load_rulebook()['sources']['ALBILAD']['name']} rule 505, p. 154 (total assets)"

# The scope variants that add a part to the provider's figure, by the part they add.
# What the estimate of unreported interest is multiplied by (undisclosed_interest). An amount to give
# away always takes the larger one: too little is the worse mistake.
ESTIMATE_MARGINS = {"fed_rates": 1, "fed_rates_doubled": 2}
GIVEN_AWAY_MARGIN = 2
SCOPE_PARTS = {
    "borrowings_and_finance_leases": "finance_leases",
    "cash_plus_interest_bearing_securities": "interest_bearing_securities",
}

# What an unknown input leaves unknown; market_cap feeds only the market-cap method.
UNKNOWN_INPUT_AFFECTS = {
    "market_cap": ["market_cap_method.debt", "market_cap_method.deposits"],
    "interest_bearing_debt": ["debt"],
    "interest_bearing_deposits": ["deposits"],
    "total_income": ["non_permissible_income", "purification"],
    "non_permissible_income": ["non_permissible_income", "purification"],
    "total_assets": ["debt", "deposits", "tangible_assets"],
    "tangible_assets": ["tangible_assets"],
    "outstanding_shares": ["purification"],
    "statement_date": ["debt", "deposits", "non_permissible_income", "tangible_assets", "purification"],
    "as_of": ["debt", "deposits", "non_permissible_income", "tangible_assets", "purification"],
}

PROHIBITED_KEYWORDS = {
    "alcohol",
    "liquor",
    "brewer",
    "brewery",
    "breweries",
    "distiller",
    "distillery",
    "distilleries",
    "winery",
    "wineries",
    "malt beverage",
    "brandy",
    "distilled spirits",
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
    "credit services",
    "personal credit",
    "business credit",
    "savings institution",
    "adult entertainment",
    "pornography",
    "tobacco",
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


def validate_shares_held(value, ticker: str) -> Decimal:
    """The caller's share count as a finite, non-negative Decimal, else ValidationError."""
    if isinstance(value, bool):
        raise ValidationError(f"shares_held for {ticker} is not a number: {value!r}")
    try:
        shares = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError(f"shares_held for {ticker} is not a number: {value!r}") from None
    if not shares.is_finite():
        raise ValidationError(f"shares_held for {ticker} is not finite: {shares}")
    if shares < 0:
        raise ValidationError(f"shares_held for {ticker} is negative: {shares}")
    return shares


def matches_keyword(text: str, keywords) -> bool:
    text = text.lower()
    return any(re.search(_keyword_pattern(keyword.lower()), text) for keyword in keywords)


def _today() -> date:
    return date.today()


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def _whole_months(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + end.month - start.month
    return months - 1 if _add_months(start, months) > end else months


class ScreenEngine:
    def __init__(
        self,
        provider: DataProvider,
        thresholds: Optional[dict] = None,
        *,
        today: Optional[date] = None,
        profile: Optional[str] = None,
        rulings: Optional[dict] = None,
        company_reviews: Optional[dict] = None,
    ):
        """profile names a rulings profile (default owner_default); rulings overrides
        single decision points by variant name. thresholds, kept for callers, sets
        limits directly: any that differ make the profile 'custom', with no citation.
        company_reviews are the caller's own readings of single companies, by SEC CIK."""
        self.provider = provider
        self.company_reviews = check_company_reviews(company_reviews)
        self.rulings = resolve(profile, rulings, thresholds)
        self.thresholds = self.rulings.thresholds()
        self.max_age_months = self.rulings.value("statement_age")
        self.headline_basis = self.rulings.value("headline_basis")
        # None reads the clock at each screen.
        self.today = today

    def _data_period(self, financials) -> dict:
        today = self.today or _today()
        balance, income = financials.balance_sheet_date, financials.income_period_end
        period = {
            "balance_sheet_date": balance,
            "income_period_start": financials.income_period_start,
            "income_period_end": income,
            "income_months": self._income_months(financials),
            "screened_on": today,
            "age_months": None,
            "max_age_months": self.max_age_months,
            "stale": None,
        }
        if balance is not None:
            # The older statement decides: income for a year ending before the balance sheet is that old.
            oldest = min(d for d in (balance, income) if d is not None)
            period["age_months"] = _whole_months(oldest, today)
            period["stale"] = today > _add_months(oldest, self.max_age_months)
        return period

    @staticmethod
    def _income_months(financials) -> Optional[int]:
        start, end = financials.income_period_start, financials.income_period_end
        return None if start is None or end is None else round(((end - start).days + 1) / 30.4375)

    def _part_year(self, financials) -> Optional[str]:
        """The income period in words when it is a first year to date, else None."""
        months = self._income_months(financials)
        if months is None or months >= 12:
            return None
        return f"{months} months, {financials.income_period_start} to {financials.income_period_end}"

    def _annual_income_only(self, financials):
        part = self._part_year(financials)
        if part is None or self.rulings.value("income_period") == "year_to_date":
            return financials
        why = f"the company has no annual report yet, only {part}, and income_period=annual_only"
        return replace(
            financials, total_income=None, non_permissible_income=None, non_permissible_income_floor=None,
            ranges={k: v for k, v in financials.ranges.items() if k != "non_permissible_income"},
            missing_required=[*financials.missing_required, "total_income"],
            unknown_reasons={**(financials.unknown_reasons or {}), "total_income": why, "non_permissible_income": why})

    def _describe_period(self, period: dict) -> str:
        dates = f"balance sheet {period['balance_sheet_date'] or 'unknown'}"
        if period["income_period_end"] is not None:
            dates += f", income period ended {period['income_period_end']}"
            if (period["income_months"] or 12) < 12:
                dates += f" ({period['income_months']} months: no annual report yet)"
        if period["age_months"] is None:
            age = "age unknown"
        else:
            age = f"{period['age_months']} months old"
            if period["stale"]:
                age += f", over the {period['max_age_months']}-month limit,"
        return f"Statements: {dates}; {age} on {period['screened_on']} (limit {period['max_age_months']} months)."

    def _market_cap(self, ticker: str, financials):
        """The financials with the market cap the market_cap_date ruling asks for, and where it came from."""
        method = self.rulings.value("market_cap_date")
        if method == "provider_current":
            return financials, {"method": method, "value": financials.market_cap, "unknown_reason": None}
        lookup = getattr(self.provider, "market_cap_for", None)
        if lookup is None:
            basis = {"method": method, "value": None,
                     "unknown_reason": "the data provider has no price or share-count history"}
        else:
            basis = lookup(ticker, method, financials, self.today or _today())
        reasons = dict(financials.unknown_reasons or {})
        if basis["value"] is None:
            # Never today's figure in its place: that is a different ruling.
            reasons["market_cap"] = f"market_cap_date={method}: {basis['unknown_reason']}"
        # The provider's note describes its current market cap, which is not the one used.
        notes = [n for n in financials.estimation_notes if not n.startswith("market cap is current")]
        return replace(financials, market_cap=basis["value"], unknown_reasons=reasons, estimation_notes=notes), basis

    def _exact_ratio(self, numerator: Decimal, denominator: Decimal) -> Optional[Decimal]:
        try:
            if denominator == 0:
                return None
            return numerator / denominator
        except (InvalidOperation, ZeroDivisionError):
            return None

    def _breaches(self, ratio: Decimal, threshold: Decimal, is_minimum: bool, screen: str) -> bool:
        if threshold == 0 and not is_minimum:
            # A zero limit forbids any amount, whatever the comparison at the limit.
            return ratio > 0
        strict = {
            "inclusive": False,
            "exclusive": True,
            "exclusive_maximums": not is_minimum,
            "exclusive_debt_deposits": screen in ("debt", "deposits"),
        }[self.rulings.value("limit_comparison")]
        if strict:
            return ratio <= threshold if is_minimum else ratio >= threshold
        return ratio < threshold if is_minimum else ratio > threshold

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

    def _apply_scopes(self, financials):
        """The debt and deposits figures counted under the debt_scope and deposits_scope rulings."""
        reasons = dict(getattr(financials, "unknown_reasons", {}) or {})
        notes = list(getattr(financials, "estimation_notes", []) or [])
        changes = {}
        for point, field, part, components in (
            ("debt_scope", "interest_bearing_debt", "finance_leases", financials.debt_components),
            ("deposits_scope", "interest_bearing_deposits", "interest_bearing_securities",
             financials.deposit_components),
        ):
            variant = self.rulings.decisions[point].variant
            if variant not in SCOPE_PARTS:
                continue
            base, extra = getattr(financials, field), (components or {}).get(part)
            ranges = financials.ranges
            if field == "interest_bearing_debt":
                combined = ranges.get("borrowings_and_finance_leases") if base is None or extra is None else None
                if combined is None and base is not None and extra is None and base.is_finite() and base >= 0:
                    # Unknown leases can only add to the borrowings, which may fail the limit alone.
                    combined = FigureRange(base, None, f"at least borrowings of {base}; finance leases unknown")
            else:
                combined = ranges.get(part) if base is not None and extra is None else None
                combined = combined and combined.plus(base, f"plus cash {base}")
            financials = replace(financials, ranges={**{k: r for k, r in ranges.items() if k != field},
                                                     **({field: combined} if combined else {})})
            if base is not None and extra is not None:
                changes[field] = base + extra
                notes.append(f"{field} adds {part.replace('_', ' ')} of {extra} ({point}={variant})")
                continue
            changes[field] = None
            if base is not None:
                reasons[field] = f"{part.replace('_', ' ')} unknown ({point}={variant}): " + reasons.get(
                    part, "the data source gives no figure for them apart")
        if not changes:
            return financials
        return dataclasses.replace(financials, **changes, unknown_reasons=reasons, estimation_notes=notes)

    def _undisclosed_interest(self, financials):
        """The provider's estimate as the range of an income the filing leaves unknown, times the ruling's margin.

        `estimates` then holds the amount to give away, always at the larger margin."""
        estimate = financials.estimates.get("non_permissible_income")
        margin = ESTIMATE_MARGINS.get(self.rulings.value("undisclosed_interest"))
        if margin is None or estimate is None or financials.non_permissible_income is not None:
            return replace(financials, estimates={}) if financials.estimates else financials

        proved = financials.ranges.get("non_permissible_income")
        if proved is not None and proved.low > estimate.low:
            estimate = replace(estimate, low=proved.low, high=max(proved.low, estimate.high))

        def times(n):
            why = estimate.why + (f"; the estimated part is multiplied by {n} as a margin" if n != 1 else "")
            return FigureRange(estimate.low, estimate.low + n * (estimate.high - estimate.low), why)

        used, give = times(margin), times(GIVEN_AWAY_MARGIN)
        if proved is not None and proved.high is not None:
            if proved.high <= used.high:
                return replace(financials, estimates={})
            give = min(give, proved, key=lambda r: r.high)
        return replace(financials, ranges={**financials.ranges, "non_permissible_income": used}, estimates={"given_away": give},
                       estimation_notes=[*financials.estimation_notes, f"non_permissible_income: {used.why}"])

    def _named_rights(self, ticker: str, financials):
        """tangible_assets with patents, brands, licenses and software, where the ruling counts them."""
        if self.rulings.value("tangible_scope") != "physical_and_named_rights":
            return financials
        physical = financials.tangible_assets
        known = financials.ranges.get("tangible_assets") if physical is None else FigureRange(
            physical, physical, f"physical assets {physical}")
        if known is None:
            return financials
        lookup = getattr(self.provider, "named_rights", None)
        rights = lookup(ticker, financials) if lookup else FigureRange(
            Decimal(0), None, "the data source gives no intangible assets")
        total = known + rights
        exact = total.low if total.low == total.high else None
        ranges = {k: r for k, r in financials.ranges.items() if k != "tangible_assets"}
        reasons = dict(financials.unknown_reasons)
        if exact is None:
            ranges["tangible_assets"] = total
            reasons["tangible_assets"] = rights.why
        return replace(financials, tangible_assets=exact, ranges=ranges, unknown_reasons=reasons,
                       estimation_notes=[*financials.estimation_notes, f"tangible_assets adds named rights: {rights.why}"])

    def _income_denominator(self, financials):
        """total_income as the npi_denominator ruling defines it; the providers give revenue.

        revenue_plus_interest adds the interest income reported outside revenue. When that
        is unknown the denominator is unknown too: revenue alone would be a smaller one.
        """
        if self.rulings.value("npi_denominator") != "revenue_plus_interest" or financials.total_income is None:
            return financials
        interest = financials.interest_income_outside_revenue
        reasons = dict(financials.unknown_reasons)
        if interest is None:
            why = reasons.get("interest_income_outside_revenue", "not provided by the data source")
            reasons["total_income"] = f"npi_denominator=revenue_plus_interest needs interest income outside revenue: {why}"
            return replace(financials, total_income=None, unknown_reasons=reasons)
        note = (f"total_income = revenue {financials.total_income} + interest income {interest} "
                "(npi_denominator=revenue_plus_interest)")
        return replace(financials, total_income=financials.total_income + interest,
                       estimation_notes=[*financials.estimation_notes, note])

    def _invalid_financials(self, financials) -> list[str]:
        # An unknown (None) input is not invalid: its screen reports it as unknown.
        amounts = {
            name: getattr(financials, name)
            for name in FINANCIAL_INPUTS
            if getattr(financials, name) is not None
        }
        problems = [f"{name} is not finite" for name, value in amounts.items() if not value.is_finite()]
        if problems:
            return problems
        problems = [f"{name} is negative" for name, value in amounts.items() if value < 0]
        for name in ("market_cap", "total_assets", "total_income", "outstanding_shares"):
            if amounts.get(name) == 0:
                problems.append(f"{name} is zero")

        def exceeds(part, whole):
            return part in amounts and whole in amounts and amounts[part] > amounts[whole]

        if exceeds("tangible_assets", "total_assets"):
            problems.append("tangible_assets exceed total_assets")
        if exceeds("non_permissible_income", "total_income"):
            problems.append("non_permissible_income exceeds total_income")
        income = financials.ranges.get("non_permissible_income")
        if income and "non_permissible_income" not in amounts and amounts.get("total_income", income.low) < income.low:
            problems.append("the least non_permissible_income can be exceeds total_income")
        return problems

    def _most_owed(self, financials, shares_held) -> dict:
        """Purification of a stock whose non-permissible income is known only to be at most a figure."""
        estimated = financials.estimates.get("given_away")
        most = (estimated or financials.ranges["non_permissible_income"]).high
        methods = share_count_methods(
            replace(financials, non_permissible_income=most), financials.outstanding_shares is not None, shares_held)
        basis = methods[self.rulings.value("purification_share_basis")]
        percentage = (most / financials.total_income * 100).quantize(Decimal("0.01"), rounding=ROUND_UP)
        return {
            "status": "maximum",
            "reason": ("the company does not report its interest income; estimated on the high side at "
                       if estimated else "the exact amount is unknown; at most ")
                      + f"{percentage}% of income and {basis['wash_amount_per_share'] or 'an unknown amount'} per share"
                      + ("" if estimated else " is to be given away"),
            "estimated": bool(estimated),
            "maximum": {
                "non_permissible_income": most,
                "wash_percentage": percentage,
                "wash_amount_per_share": basis["wash_amount_per_share"],
                "investor_wash_amount": basis["investor_wash_amount"],
            },
        }

    def _unknown_inputs(self, names: list[str], reasons: dict) -> list[dict]:
        return [
            {
                "input": name,
                "reason": reasons.get(name) or "not provided by the data source",
                "affects": UNKNOWN_INPUT_AFFECTS.get(name, []),
            }
            for name in names
        ]

    def _report(self, result: ScreeningResult) -> str:
        verdict = {
            "compliant": "compliant",
            "non_compliant": "non-compliant",
            "insufficient_data": "insufficient data, compliance cannot be established",
        }[result.status]
        lines = [f"{result.ticker}: {verdict}."]
        if result.reason_codes:
            lines.append("Reasons: " + ", ".join(result.reason_codes) + ".")
        if result.review_flags:
            lines.append("Review flags: " + ", ".join(result.review_flags) + ".")
        if result.unknown_inputs:
            lines.append(
                "UNKNOWN inputs: "
                + "; ".join(f"{u['input']} ({u['reason']})" for u in result.unknown_inputs)
                + "."
            )
        if result.screens:
            lines.append(
                "Screens: "
                + ", ".join(
                    f"{name} {'UNKNOWN' if s['status'] == 'unknown' else s['status']}"
                    for name, s in result.screens.items()
                )
                + "."
            )
        ratios = result.ratios

        def show(key):
            value = ratios.get(key)
            # Without screens (a sector exclusion) the ratios were not computed, not unknown.
            return "unknown" if value is None and result.screens else value

        lines.append(
            "Ratios: debt/market_cap={d}, deposits/market_cap={dep}, non_perm_income%={npi}, tangible_assets%={ta}".format(
                d=show("debt_to_market_cap"),
                dep=show("interest_deposits_to_market_cap"),
                npi=show("non_permissible_income_pct"),
                ta=show("tangible_assets_pct"),
            )
        )
        if result.methodologies:
            book = result.methodologies.get("total_assets_method", {})
            market = result.methodologies.get("market_cap_method", {})
            lines.append(
                f"Methodologies ({HEADLINE_WORDING[result.headline_basis]}): total_assets_method={book.get('status')}, "
                f"market_cap_method={market.get('status')}."
            )
            failed = [
                f"{name} ({', '.join(m['reason_codes'])})"
                for name, m in result.methodologies.items()
                if m.get("status") == "non_compliant" and name in DECIDING_METHODS[result.headline_basis]
            ]
            if failed and not (result.compliant and result.headline_basis == "either_may_pass"):
                lines.append("Failed by: " + "; ".join(failed) + ".")
        if result.estimated_inputs:
            lines.append("ESTIMATED, not reported by the company: " + ", ".join(result.estimated_inputs) + ".")
        for d in result.decided_from_range:
            lines.append(
                f"Decided from a range: {d['check']} ({d['method']}) {d['status']}, {d['input']} between {d['low']} and "
                f"{'no upper bound' if d['high'] is None else d['high']} (ratio {d['low_ratio']} to {d['high_ratio']}, "
                f"limit {d['threshold']}): {d['why']}.")
        if result.wash_percentage is not None:
            lines.append(f"Wash %: {result.wash_percentage}")
        if result.wash_amount_per_share is not None:
            lines.append(f"Wash per share: {result.wash_amount_per_share}")
        if result.investor_wash_amount is not None:
            lines.append(f"Investor wash amount: {result.investor_wash_amount}")
        purification = result.purification
        if purification.get("status") not in (None, "computed"):
            lines.append(f"Purification: {purification['status']} ({purification['reason']}).")
        if purification.get("covers"):
            lines.append(f"Purification covers {purification['covers']}.")
        if result.share_count_methods:
            lines.append(describe_share_methods(result.share_count_methods) + ".")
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
        reasons: Optional[dict] = None,
    ) -> ScreeningResult:
        # reasons: why each missing input is unknown; without it, detail stands for all of them.
        report = f"{ticker}: insufficient data to evaluate."
        if missing_inputs and reasons:
            report += " Missing: " + "; ".join(f"{n} ({reasons[n]})" for n in missing_inputs) + "."
        elif missing_inputs:
            report += " Missing: " + ", ".join(missing_inputs) + "."
        if detail:
            report += f" {detail}"
        if review_flags:
            report += " Review flags: " + ", ".join(review_flags) + "."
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
            unknown_inputs=self._unknown_inputs(
                missing_inputs or [], reasons or dict.fromkeys(missing_inputs or [], detail or None)
            ),
            purification={"status": "unknown", "reason": "no screen could be run"},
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

    def _describe_rulings(self) -> str:
        parts = []
        for point, decision in self.rulings.decisions.items():
            source = "; ".join(decision.citations) or f"no source cited: {decision.pending_source}"
            parts.append(f"{point}={decision.variant} ({source})")
        stamp = self.rulings.stamp()
        overrides = "".join(f", {point} overridden" for point, d in stamp.items() if d["overridden"])
        text = (
            f"Methodology {self.rulings.methodology_version}, profile {self.rulings.profile}{overrides}: "
            + "; ".join(parts) + "."
        )
        deviations = [f"{point}: {d['profile_deviation']}" for point, d in stamp.items() if d["profile_deviation"]]
        if deviations:
            text += " Not the profile source's own method: " + " ".join(deviations)
            # Looser departures matter most: they can pass what the source would fail.
            looser = [p for p, d in stamp.items() if (d["profile_deviation"] or "").startswith(("Looser", "Either way"))]
            if looser:
                text += f" Can be looser than the source of profile {self.rulings.profile} on: " + ", ".join(looser) + "."
        return text

    def screen(
        self,
        ticker: str,
        shares_held: Optional[Decimal] = None,
        *,
        fail_on_insufficient_data: bool = True,
    ) -> ScreeningResult:
        result = self._screen(ticker, shares_held, fail_on_insufficient_data=fail_on_insufficient_data)
        result.methodology_version = self.rulings.methodology_version
        result.profile = self.rulings.profile
        result.rulings = self.rulings.stamp()
        result.report += " " + self._describe_rulings()
        return result

    def _screen(
        self,
        ticker: str,
        shares_held: Optional[Decimal],
        *,
        fail_on_insufficient_data: bool,
    ) -> ScreeningResult:
        ticker = ticker.upper()
        if shares_held is not None:
            shares_held = validate_shares_held(shares_held, ticker)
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
        industry_matches = (
            classify_industry(profile) + employer_code(profile)
            + company_review(profile, self.company_reviews)
        )
        table_hits = [m for m in industry_matches if m["classification"] == "prohibited"]
        # How mixed and unmapped industries affect the verdict awaits the owner's
        # ruling (Methodology Rule "Prohibited activity exclusion"), so they only flag.
        review_flags = []
        if needs_revenue_check(industry_matches):
            review_flags.append("industry_needs_revenue_check")
        if any(m["classification"] == "unmapped" for m in industry_matches):
            review_flags.append("industry_unmapped")
        # Owner ruling 2026-12-17: a "review" industry (weapons) does not stop the
        # screen; the stock screens on its ratios and the result carries the entry's flag.
        for m in industry_matches:
            if m["classification"] == "review" and m["flag"] not in review_flags:
                review_flags.append(m["flag"])
        industry_note = self._industry_note(industry_matches)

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
        cited = next((m["prohibited_sales"] for m in industry_matches if m.get("prohibited_sales")), None)
        # Owner ruling 2026-12-17: without an industry the sector screen cannot pass.
        unknown = industry_unknown(industry_matches)
        if not unknown:
            return self._screen_figures(ticker, shares_held, cited, industry, fail_on_insufficient_data)
        # Owner ruling 2026-12-31: one failed check decides. No finding about the business undoes it.
        try:
            result = self._screen_figures(ticker, shares_held, cited, industry, False)
        except (UpstreamDataError, ValidationError):
            result = None
        if result is not None and result.status == "non_compliant":
            result.review_flags = [*result.review_flags, "industry_unknown"]
            result.report += f" Industry unknown: {unknown}; the failed check decides without it."
            result.screens = self._without_the_business(result.screens)
            result.methodologies = {
                name: self._method_without_the_business(m) for name, m in result.methodologies.items()
            }
            if result.screens.get("non_permissible_income", {}).get("status") == "unknown":
                result.ratios = {**result.ratios, "non_permissible_income_pct": None}
            return result
        if fail_on_insufficient_data:
            raise UpstreamDataError(
                f"Industry of {ticker} is unknown ({unknown}); the sector screen cannot pass",
                missing_inputs=["industry"],
            )
        screens = self._without_the_business(result.screens) if result else {}
        shown = ", ".join(f"{name} {s['status']}" for name, s in screens.items())
        blocked = self._insufficient_data_result(
            ticker,
            "industry_unknown",
            missing_inputs=["industry"],
            detail=f"Industry unknown: {unknown}; the sector screen cannot pass."
                   + (f" Screens of the figures alone, not a verdict: {shown}." if shown else ""),
            citation=AAOIFI_CITATIONS["sector_exclusion"],
            **industry,
        )
        if screens:
            blocked.screens, blocked.headline_basis = screens, result.headline_basis
            blocked.data_period, blocked.market_cap_basis = result.data_period, result.market_cap_basis
            blocked.methodologies = {
                name: self._method_without_the_business(m) for name, m in result.methodologies.items()
            }
        return blocked

    @staticmethod
    def _without_the_business(screens: dict) -> dict:
        """What the figures show when the business is unknown. The income check counts interest and
        similar income, not what the business itself sells, so it cannot pass here."""
        screens = dict(screens)
        income = screens.get("non_permissible_income")
        if income and income["status"] == "pass":
            screens["non_permissible_income"] = {
                **income, "status": "unknown", "ratio": None,
                "reason": "only interest and similar income was counted; what the business sells is not known",
            }
        return screens

    def _method_without_the_business(self, method: dict) -> dict:
        """One method's figures, which cannot make it compliant while the business is unknown."""
        screens = self._without_the_business(method["screens"])
        shown = {**method, "screens": screens}
        if screens.get("non_permissible_income", {}).get("ratio") is None:
            shown["ratios"] = {**method["ratios"], "non_permissible_income_pct": None}
        if method["status"] == "compliant":
            shown.update(compliant=False, status="insufficient_data", reason_codes=["industry_unknown"])
        return shown

    @staticmethod
    def _industry_note(industry_matches: list) -> str:
        return " Industry table: " + "; ".join(describe(m) for m in industry_matches) + "."

    def _screen_figures(
        self, ticker: str, shares_held: Optional[Decimal], cited: Optional[dict], industry: dict,
        fail_on_insufficient_data: bool,
    ) -> ScreeningResult:
        """The ratio screens, for a business the sector screen does not exclude."""
        industry_matches, review_flags = industry["industry_matches"], industry["review_flags"]
        try:
            financials = self.provider.get_financials(ticker)
        except (UpstreamDataError, ValidationError) as exc:
            return self._fetch_failure(ticker, exc, fail_on_insufficient_data, **industry)
        if not financials:
            if fail_on_insufficient_data:
                raise UpstreamDataError(f"Missing financial data for {ticker}")
            return self._insufficient_data_result(ticker, "missing_required_data", **industry)

        financials, market_cap_basis = self._market_cap(ticker, financials)
        if cited:
            financials = cited_sales.apply(financials, cited)
        if self.rulings.value("unclear_figures") != "decide_from_range":
            financials = replace(financials, ranges={})
        financials = self._undisclosed_interest(financials)
        financials = self._annual_income_only(financials)
        financials = self._apply_scopes(financials)
        financials = self._named_rights(ticker, financials)
        financials = self._income_denominator(financials)
        unknown = [name for name in FINANCIAL_INPUTS if getattr(financials, name) is None]
        given = getattr(financials, "unknown_reasons", {}) or {}
        reasons = {n: given.get(n) or "not provided by the data source" for n in [*unknown, "as_of"]}
        missing_required = list(getattr(financials, "missing_required", []) or [])

        def name_missing(result):
            if missing_required and not result.missing_inputs:
                result.reason_codes.insert(0, "missing_required_data")
                result.missing_inputs = unknown
                result.unknown_inputs = self._unknown_inputs(unknown, reasons)
                result.report += " Missing: " + "; ".join(f"{n} ({reasons[n]})" for n in unknown) + "."
            return result

        problems = self._invalid_financials(financials)
        if problems:
            if fail_on_insufficient_data:
                raise ValidationError(f"Invalid financial data for {ticker}: {'; '.join(problems)}")
            return name_missing(self._insufficient_data_result(
                ticker,
                "invalid_financial_data",
                estimation_notes=getattr(financials, "estimation_notes", []),
                detail="Invalid: " + "; ".join(problems) + ".",
                **industry,
            ))

        period = self._data_period(financials)
        period_note = " " + self._describe_period(period)
        stale_context = {
            "estimation_notes": getattr(financials, "estimation_notes", []),
            "citation": "; ".join(self.rulings.decisions["statement_age"].citations),
            **industry,
        }
        if period["age_months"] is None and missing_required:
            missing = unknown + [n for n in missing_required if n not in unknown]
            if fail_on_insufficient_data:
                raise UpstreamDataError(
                    f"Unknown inputs for {ticker}: " + "; ".join(f"{n} ({reasons[n]})" for n in missing),
                    missing_inputs=missing,
                )
            result = self._insufficient_data_result(
                ticker, "missing_required_data", missing_inputs=missing, reasons=reasons, **stale_context,
            )
        elif period["age_months"] is None:
            # Owner ruling 2026-12-17: an undated statement cannot show it is recent enough.
            if fail_on_insufficient_data:
                raise UpstreamDataError(
                    f"Statement date of {ticker} is unknown; its age cannot be checked",
                    missing_inputs=["statement_date"],
                )
            result = self._insufficient_data_result(
                ticker,
                "statement_date_unknown",
                missing_inputs=["statement_date"],
                detail=(getattr(financials, "unknown_reasons", {}) or {}).get(
                    "statement_date", "no balance-sheet date was given"
                ) + "; the statements' age cannot be checked.",
                **stale_context,
            )
        elif any(d is not None and d > period["screened_on"] for d in (
            financials.balance_sheet_date, financials.income_period_end
        )):
            if fail_on_insufficient_data:
                raise ValidationError(f"Statement date of {ticker} is after the screening date")
            result = self._insufficient_data_result(
                ticker, "invalid_financial_data", detail="Invalid: statement date is after the screening date.",
                **stale_context,
            )
        elif period["stale"]:
            if fail_on_insufficient_data:
                raise UpstreamDataError(
                    f"Financials of {ticker} are {period['age_months']} months old, "
                    f"over the {self.max_age_months}-month limit"
                )
            result = self._insufficient_data_result(ticker, "stale_financials", **stale_context)
        else:
            result = None
        if result is not None:
            result = name_missing(result)
            result.data_period = period
            result.market_cap_basis = market_cap_basis
            result.report += period_note
            return result
        # More shares than exist is a typo or a one-class share count, and either way the
        # investor's wash amount computed from it would be wrong, so stop rather than flag.
        if shares_held is not None and financials.outstanding_shares is not None:
            if shares_held > financials.outstanding_shares:
                raise ValidationError(
                    f"shares_held for {ticker} ({shares_held}) exceeds its outstanding shares "
                    f"({financials.outstanding_shares})"
                )

        def exact(numerator, denominator):
            num, den = getattr(financials, numerator), getattr(financials, denominator)
            if num is None or den is None:
                return None
            return self._exact_ratio(num, den)

        def from_range(numerator, denominator, threshold, is_minimum, screen):
            """(status, detail) of a check on a figure known only within a range; (None, None) without one."""
            known, den = financials.ranges.get(numerator), getattr(financials, denominator)
            if known is None or den is None or getattr(financials, numerator) is not None:
                return None, None
            low = self._exact_ratio(known.low, den)
            high = None if known.high is None else self._exact_ratio(known.high, den)
            worst, best = (low, high) if is_minimum else (high, low)
            if worst is not None and not self._breaches(worst, threshold, is_minimum, screen):
                status = "pass"
            elif best is not None and self._breaches(best, threshold, is_minimum, screen):
                status = "fail"
            else:
                status = "unknown"
            return status, {
                "input": numerator, "low": known.low, "high": known.high,
                "low_ratio": self._round_ratio(low), "high_ratio": self._round_ratio(high),
                "decided": status != "unknown", "why": known.why,
            }

        def pct(numerator, denominator):
            num, den = getattr(financials, numerator), getattr(financials, denominator)
            if num is None or den is None:
                return None
            return self._pct(num, den)

        def evaluate_method(base):
            """Screens on `base` (total_assets or market_cap); tangible assets always use total assets."""
            screens = {}
            codes = []
            for screen, numerator, threshold_key, is_minimum, fail_code in SCREENS:
                denominator = {
                    "non_permissible_income": "total_income",
                    "tangible_assets": "total_assets",
                }.get(screen, base)
                missing = [n for n in (numerator, denominator) if getattr(financials, n) is None]
                ratio = exact(numerator, denominator)
                threshold = self.thresholds[threshold_key]
                floor = financials.non_permissible_income_floor if numerator == "non_permissible_income" else None
                ranged, detail = (None, None) if threshold is None else from_range(
                    numerator, denominator, threshold, is_minimum, screen)
                if threshold is None:
                    point = LIMIT_POINTS[threshold_key]
                    status = "pass"
                    reason = f"no limit under {point}={self.rulings.decisions[point].variant}"
                elif missing == [numerator] and floor is not None and self._breaches(
                    self._exact_ratio(floor, getattr(financials, denominator)) or Decimal(0), threshold, False, screen
                ):
                    # Owner ruling 2026-12-17: the known part alone is over the limit, so the whole is too.
                    status = "fail"
                    reason = f"{numerator} unknown: {reasons[numerator]}; its known part ({floor}) alone is over the limit"
                    codes.append(fail_code)
                elif ranged in ("pass", "fail"):
                    status = ranged
                    top = "no upper bound" if detail["high"] is None else f"{detail['high']} ({detail['high_ratio']})"
                    reason = (f"decided from a range: {numerator} is unclear, but between {detail['low']} "
                              f"({detail['low_ratio']}) and {top}, limit {threshold}")
                    if ranged == "fail":
                        codes.append(fail_code)
                elif (missing == ["market_cap"] and getattr(financials, numerator) == 0
                      and not self._breaches(Decimal(0), threshold, is_minimum, screen)):
                    # A company's market cap is above zero, so none of it is a share of 0 whatever it is.
                    status, ratio = "pass", Decimal(0)
                    reason = f"{numerator} is 0, so its share of any market cap is 0"
                elif missing:
                    status = "unknown"
                    reason = "; ".join(f"{n} unknown: {reasons[n]}" for n in missing)
                    if ranged:
                        reason += (f"; its range, {detail['low_ratio']} to {detail['high_ratio'] or 'no upper bound'}, "
                                   f"has the limit {threshold} inside it")
                elif ratio is None:
                    status, reason = "unknown", "ratio could not be calculated"
                elif self._breaches(ratio, threshold, is_minimum, screen):
                    status, reason = "fail", None
                    codes.append(fail_code)
                else:
                    status, reason = "pass", None
                screens[screen] = {
                    "status": status,
                    "ratio": self._round_ratio(ratio),
                    "threshold": threshold,
                    "comparison": "minimum" if is_minimum else "maximum",
                    "reason": reason,
                }
                if detail:
                    screens[screen]["range"] = detail
            # A failed screen decides the verdict on its own; otherwise any unknown
            # screen means compliance is not established.
            if codes:
                status = "non_compliant"
            elif any(s["status"] == "unknown" for s in screens.values()):
                status = "insufficient_data"
            else:
                status = "compliant"
            return status, codes, screens

        ratios = {
            "debt_to_market_cap": self._round_ratio(exact("interest_bearing_debt", "market_cap")),
            "interest_deposits_to_market_cap": self._round_ratio(exact("interest_bearing_deposits", "market_cap")),
            "debt_to_total_assets": self._round_ratio(exact("interest_bearing_debt", "total_assets")),
            "interest_deposits_to_total_assets": self._round_ratio(exact("interest_bearing_deposits", "total_assets")),
            "non_permissible_income_pct": pct("non_permissible_income", "total_income"),
            "tangible_assets_pct": pct("tangible_assets", "total_assets"),
        }

        deciding = DECIDING_METHODS[self.headline_basis]
        citations = [AAOIFI_CITATIONS["market_cap_basis"]] if "market_cap_method" in deciding else []
        if "total_assets_method" in deciding:
            citations.append(TOTAL_ASSETS_CITATION)
        for point, key in LIMIT_CITATIONS:
            decision = self.rulings.decisions[point]
            # The short AAOIFI form stands only for the default variant, and only when AAOIFI is all it cites.
            if not decision.citations:
                citations.append(f"{point}={decision.variant} ({self.rulings.value_text[point]}): no source cited")
            elif decision.citations == _DEFAULT_RULINGS.decisions[point].citations and all(
                c.startswith("AAOIFI ") for c in decision.citations
            ):
                citations.append(AAOIFI_CITATIONS[key])
            else:
                citations.extend(decision.citations)
        for point in ("debt_scope", "deposits_scope"):
            scope = self.rulings.decisions[point]
            citations.append(f"{point}={scope.variant}: " + "; ".join(scope.citations))

        book_status, book_codes, book_screens = evaluate_method("total_assets")
        market_status, market_codes, market_screens = evaluate_method("market_cap")
        by_method = {"total_assets_method": book_screens, "market_cap_method": market_screens}
        decided_from_range = [
            {"check": name, "method": method, "status": s["status"], "threshold": s["threshold"],
             **{k: v for k, v in s["range"].items() if k != "decided"}}
            for method in deciding for name, s in by_method[method].items() if s.get("range", {}).get("decided")
        ]

        def settled(name):
            # A range stands in for a missing required figure once it passes all of its checks.
            every = any if self.headline_basis == "either_may_pass" else all
            return any(d["input"] == name for d in decided_from_range) and every(
                by_method[method][screen]["status"] == "pass"
                for method in deciding for screen, numerator, *_ in SCREENS if numerator == name)

        figures_found = all(settled(name) for name in missing_required)
        if not figures_found:
            # Owner ruling 2026-12-31: no missing figure can undo a failed check, so a failure stands.
            book_status, market_status = (
                s if s == "non_compliant" else "insufficient_data" for s in (book_status, market_status))

        uncalculable = [
            name
            for name, s in list(book_screens.items()) + list(market_screens.items())
            if s["reason"] == "ratio could not be calculated"
        ]
        if uncalculable:
            if fail_on_insufficient_data:
                raise ValidationError(f"Invalid ratio calculation for {ticker}")
            return self._insufficient_data_result(
                ticker,
                "invalid_ratio_calculation",
                estimation_notes=getattr(financials, "estimation_notes", []),
                **industry,
            )

        methodologies = {
            "total_assets_method": {
                "compliant": book_status == "compliant",
                "status": book_status,
                "reason_codes": book_codes,
                "ratios": {
                    "debt_to_total_assets": ratios.get("debt_to_total_assets"),
                    "interest_deposits_to_total_assets": ratios.get("interest_deposits_to_total_assets"),
                    "non_permissible_income_pct": ratios.get("non_permissible_income_pct"),
                    "tangible_assets_pct": ratios.get("tangible_assets_pct"),
                },
                "screens": book_screens,
            },
            "market_cap_method": {
                "compliant": market_status == "compliant",
                "status": market_status,
                "reason_codes": market_codes,
                "ratios": {
                    "debt_to_market_cap": ratios.get("debt_to_market_cap"),
                    "interest_deposits_to_market_cap": ratios.get("interest_deposits_to_market_cap"),
                    "non_permissible_income_pct": ratios.get("non_permissible_income_pct"),
                    "tangible_assets_pct": ratios.get("tangible_assets_pct"),
                },
                "screens": market_screens,
            },
        }

        # The headline_basis ruling picks the methods that decide; the others are reported only.
        # Each headline screen is the worse of the two methods' (fail, then unknown), or the better
        # one where either may pass; book on a tie.
        rank = {"fail": 2, "unknown": 1, "pass": 0}
        either = self.headline_basis == "either_may_pass"
        screens = {
            name: (min if either else max)(
                ({**methodologies[method]["screens"][name], "method": method} for method in deciding),
                key=lambda s: rank[s["status"]],
            )
            for name in book_screens
        }
        if either:
            failing = [code for name, _, _, _, code in SCREENS if screens[name]["status"] == "fail"]
            undecided = not figures_found or any(s["status"] == "unknown" for s in screens.values())
        else:
            failing = [c for name in deciding if methodologies[name]["status"] == "non_compliant"
                       for c in methodologies[name]["reason_codes"]]
            undecided = any(methodologies[name]["status"] == "insufficient_data" for name in deciding)
        status = "non_compliant" if failing else "insufficient_data" if undecided else "compliant"
        compliant = status == "compliant"
        reason_codes = list(dict.fromkeys(failing)) or (["missing_required_data"] if undecided else [])

        if status == "insufficient_data" and fail_on_insufficient_data:
            raise UpstreamDataError(
                f"Unknown inputs for {ticker}: "
                + "; ".join(f"{n} ({reasons[n]})" for n in unknown),
                missing_inputs=unknown,
            )

        wash_percentage = None
        wash_amount_per_share = None
        investor_wash = None
        npi = financials.non_permissible_income
        if status == "non_compliant":
            purification = {"status": "not_applicable", "reason": "the stock is not compliant"}
        elif status == "insufficient_data":
            income_unknown = [n for n in ("non_permissible_income", "total_income") if n in unknown]
            # No lower bound is given: a partial figure would understate what must be
            # given away, and it would be read as the amount to pay.
            if income_unknown:
                reason = "; ".join(f"{n} unknown: {reasons[n]}" for n in income_unknown)
                purification = {"status": "unknown", "reason": reason + "; no amount or lower bound is given"}
            else:
                purification = {"status": "unknown", "reason": "compliance is not established"}
        elif npi is None:
            purification = self._most_owed(financials, shares_held)
        elif npi == 0:
            purification = {"status": "not_required", "reason": "non-permissible income is 0"}
        else:
            wash_percentage = self._pct(npi, financials.total_income)
            if financials.outstanding_shares is None:
                purification = {
                    "status": "unknown",
                    "reason": f"outstanding_shares unknown: {reasons['outstanding_shares']}; no per-share amount is given",
                }
            else:
                purification = {"status": "computed", "reason": None}
                wash_amount_per_share, investor_wash = wash_amounts(
                    npi, Decimal("1"), financials.outstanding_shares, shares_held
                )
        methods = share_count_methods(financials, purification["status"] == "computed", shares_held)
        if purification["status"] == "computed" and self.rulings.value("purification_share_basis") == "normalized":
            normalized = methods["normalized"]
            wash_amount_per_share = normalized["wash_amount_per_share"]
            investor_wash = normalized["investor_wash_amount"]
            if wash_amount_per_share is None:
                # Never the equal-weight amount in its place: that is a different ruling.
                purification = {
                    "status": "unknown",
                    "reason": f"normalized share count unknown: {normalized['unknown_reason']}; no per-share amount is given",
                }

        part_year = self._part_year(financials)
        if part_year and purification["status"] in ("computed", "maximum"):
            purification["covers"] = f"{part_year}; not a full year"

        result = ScreeningResult(
            ticker=ticker,
            compliant=compliant,
            status=status,
            reason_codes=reason_codes,
            ratios=ratios,
            wash_percentage=wash_percentage,
            wash_amount_per_share=wash_amount_per_share,
            citations=citations + [AAOIFI_CITATIONS["purification"]],
            report="",
            investor_wash_amount=investor_wash,
            estimation_notes=getattr(financials, "estimation_notes", []),
            methodologies=methodologies,
            missing_inputs=unknown,
            industry_matches=industry_matches,
            review_flags=review_flags,
            screens=screens,
            headline_basis=self.headline_basis,
            unknown_inputs=self._unknown_inputs(unknown, reasons),
            purification=purification,
            share_count_methods=methods,
            data_period=period,
            non_permissible_income_coverage=getattr(financials, "non_permissible_income_coverage", ""),
            market_cap_basis=market_cap_basis,
            decided_from_range=decided_from_range,
            estimated_inputs=["non_permissible_income"] if compliant and financials.estimates else [],
        )
        market_note = " " + market_cap_history.describe(market_cap_basis)
        result.report = self._report(result) + period_note + market_note + self._industry_note(industry_matches)
        return result
