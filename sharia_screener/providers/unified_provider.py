from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from decimal import Decimal, ROUND_UP
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError, ValidationError
from sharia_screener.models import CompanyProfile, FigureRange, Financials, ShareClass, ShareClasses
from sharia_screener.providers.base import DataProvider
from sharia_screener.screening import PROHIBITED_KEYWORDS, matches_keyword
from sharia_screener.datasources import currency, figure_ranges, filing_gaps, interest_estimate, interest_rates, named_rights, prospectus
from sharia_screener.datasources.filing_linkbase import FilingLinkbases
from sharia_screener.datasources.foreign_filings import ForeignFilings
from sharia_screener.datasources.fed_rates import FedRates
from sharia_screener.datasources.sec_prices import SecPriceSource
from sharia_screener.datasources.market_cap_source import MarketCapSource
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.datasources.sec_filing_source import (
    SecFilingSource,
    balance_sheet_classes,
    cover_share_count,
    revenue_by_axis,
)
from sharia_screener.datasources.share_classes import equal_classes, issuer_classes, with_listed_classes


def _decimal_or_none(value) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))



def _member_words(member: str) -> str:
    """'brka:InsuranceCorporateAndOtherMember' -> 'Insurance Corporate And Other', for keyword matching."""
    name = member.split(":")[-1]
    name = name[: -len("Member")] if name.endswith("Member") else name
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)


def _without_exclusions(name: str) -> str:
    """'Product And Services Excluding Financial Services' -> 'Product And Services': what is left out is not held."""
    return re.split(r"\b(?:excluding|excludes|except|without|other than)\b", name, maxsplit=1, flags=re.IGNORECASE)[0]


def _missing_reasons(sec_fin: dict) -> dict:
    """Why each required figure is missing, by input name; each reason is about that figure only."""
    if not sec_fin:
        return dict.fromkeys(
            ("interest_bearing_debt", "total_income", "total_assets", "tangible_assets", "as_of"),
            "SEC has no XBRL company facts for this ticker")
    tangible = next((n.split(": ", 1)[1] for n in sec_fin.get("tangible_assets_notes") or []
                     if n.startswith("tangible_assets unknown: ")), None)
    if not sec_fin.get("balance_sheet_date"):
        tangible = "no total assets figure, so there is no balance-sheet date to read property at"
    return {
        "interest_bearing_debt": sec_fin.get("debt_problem") or "no debt figure in the SEC data",
        "total_income": sec_fin.get("income_problem") or "SEC's data gives no full-year revenue from an annual report (10-K) under the revenue "
                        "tags the screener reads; a newly listed company may not have filed one yet",
        "total_assets": "SEC's data gives no total assets on or after the end of the income year",
        "tangible_assets": tangible or "no property figure in the SEC data",
        "as_of": "no dated annual income or balance sheet in the SEC data",
    }


def _statement_date(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


class UnifiedProvider(DataProvider):
    """
    Screens on figures from the bodies that publish them: the SEC (filings, prices) and
    the Federal Reserve (exchange rates). `prices` takes a licensed price source instead of
    the SEC's (see market_cap_source.py).
    """

    def __init__(self, sec_user_agent: Optional[str] = None, segment_rules: Optional[dict] = None,
                 prices=None, kept_files=None):
        self.sec = SecXbrlSource(user_agent=sec_user_agent, kept=kept_files)
        self.filings = SecFilingSource(self.sec)
        self.linkbases = FilingLinkbases(self.sec)
        self.prices = prices or SecPriceSource(self.sec)
        self.rates = FedRates()
        self.segment_rules = segment_rules or {}

    @property
    def foreign(self) -> ForeignFilings:
        return ForeignFilings(self.sec, self.filings, self.prices, self.rates)

    def get_company_profile(self, ticker: str) -> CompanyProfile:
        try:
            sec_profile = self.sec.get_profile(ticker) or {}
        except UpstreamDataError as exc:
            raise UpstreamDataError(f"SEC profile lookup failed for {ticker.upper()}: {exc}") from exc
        name = sec_profile.get("name") or ""
        if not name:
            raise UpstreamDataError(f"No profile data found for {ticker.upper()}", missing_inputs=["name"])
        sic, industry = sec_profile.get("sic") or "", sec_profile.get("industry") or ""
        if not sic and not industry:
            raise UpstreamDataError(
                f"No industry classification for {ticker.upper()}; "
                "the prohibited activity screen cannot be applied",
                missing_inputs=["industry"],
            )

        return CompanyProfile(
            ticker=ticker.upper(),
            name=name,
            sector="",
            industry=industry,
            prohibited_activities=[],
            sic_code=sic,
            cik=sec_profile.get("cik") or "",
            ein=sec_profile.get("ein") or "",
            industry_sources=[{"from": "SEC submissions (sic, sicDescription)", "sic": sic, "label": industry}],
        )

    def _segment_rules(self) -> tuple[list[str], list[str]]:
        prohibited = [k.lower() for k in self.segment_rules.get("prohibited_keywords", [])]
        allowed = [k.lower() for k in self.segment_rules.get("allowed_keywords", [])]
        if not prohibited:
            prohibited = [k.lower() for k in PROHIBITED_KEYWORDS]
        return prohibited, allowed

    def _prohibited_segments(self, segments: list[dict]) -> list[dict]:
        prohibited, allowed = self._segment_rules()
        return [
            seg for seg in segments
            if not matches_keyword(seg["name"], allowed)
            and matches_keyword(_without_exclusions(seg["name"]), prohibited)
        ]

    def _estimate_non_permissible_from_segments(self, segments: list[dict]) -> Decimal:
        return sum((Decimal(str(seg["revenue"])) for seg in self._prohibited_segments(segments)), Decimal("0"))

    def _segment_revenue(self, ticker: str, period_end: Optional[str], notes: list[str],
                         unit: Optional[str] = None, start: Optional[str] = None) -> tuple[Optional[Decimal], Optional[Decimal]]:
        """Prohibited revenue in the latest annual report's (or first year's 10-Q's) segment and product axes (None when none were
        read), and the most it can be (None when that is not known).

        Axes are never added together: each is a split of the same revenue, so the largest
        prohibited amount found on one axis stands. Within an axis whose members do not add
        up to total revenue (members may nest), only the largest prohibited member counts. What
        is left out that way, or because its name also covers other business, is in the most.
        """
        try:
            filing = self.filings.latest_filing(ticker)
        except UpstreamDataError as exc:
            notes.append(f"segment revenue: SEC annual filing could not be read ({exc})")
            return None, None
        if filing is None or filing.report_date != period_end:
            notes.append("segment revenue: no SEC annual filing for the income period, so none was read")
            return None, None
        if unit:
            filing = currency.filing_in_one_currency(filing, unit)
        source = f"SEC {filing.form} {filing.accession}"
        totals, axes = revenue_by_axis(filing, start)
        if not axes:
            notes.append(f"segment revenue: {source} reports no revenue by business segment or product")
            return None, None
        best, most, found, bundled = Decimal("0"), Decimal("0"), [], set()
        for axis, members in axes.items():
            matched = self._prohibited_segments([{"name": _member_words(m), "revenue": v} for m, v in members.items()])
            # "Insurance And Other" (Berkshire) also holds unnamed businesses, so none of it is counted.
            most = max(most, sum((seg["revenue"] for seg in matched), Decimal("0")))
            bundled.update(seg["name"] for seg in matched if matches_keyword(seg["name"], ["other"]))
            matched = [seg for seg in matched if seg["name"] not in bundled]
            values = [seg["revenue"] for seg in matched]
            partition = sum(members.values()) in totals
            amount = sum(values, Decimal("0")) if partition else max(values, default=Decimal("0"))
            if amount > best:
                best, found = amount, [f"{axis}: " + ", ".join(f"{seg['name']} {seg['revenue']}" for seg in matched)]
        notes.append(f"segment revenue read from {source} ({', '.join(sorted(axes))}); prohibited: "
                     + ("; ".join(found) if found else "none"))
        if bundled:
            notes.append(f"segment revenue: {', '.join(sorted(bundled))}: each names a prohibited activity together "
                         "with others, so none of it is counted")
        return best, max(best, most)

    def _share_counts(self, ticker: str, companyfacts: Optional[Decimal], notes: list[str]):
        """The equal-weight count (None when no filing gives it) and the per-class detail.

        companyfacts drops dimensioned facts, so for a filer that tags one class without a
        dimension it keeps just that class. Its count is used only when the latest annual
        filing shows one undimensioned cover-page count; per-class counts come from the filing.
        """
        def unknown(problem):
            return ShareClasses([], None, None, None, problem)

        try:
            filing = self.filings.latest_filing(ticker)
        except UpstreamDataError as exc:
            notes.append(f"shares_outstanding: SEC annual filing could not be read ({exc})")
            return None, unknown("no SEC annual filing could be read")
        if filing is None:
            notes.append("shares_outstanding: no SEC annual filing with an XBRL instance")
            return None, unknown("no SEC annual filing with an XBRL instance")
        if self.foreign.annual(ticker):
            return self.foreign.share_counts(ticker, filing, notes)
        listed = issuer_classes(filing.cik)
        equal = None if listed else equal_classes(filing, ticker)
        issuer = listed or equal
        not_classes = issuer.not_classes if issuer else frozenset()
        filing = with_listed_classes(filing, issuer)
        count = cover_share_count(filing, not_classes, frozenset(equal.weights) if equal else frozenset())
        source = f"SEC {filing.form} {filing.accession}"
        if count.total is None:
            notes.append(f"shares_outstanding: no complete share count in {source} ({count.problem})")
            return None, unknown(f"no complete per-class count in {source}")
        if issuer and issuer.accession != filing.accession:
            notes.append(f"share class weights were checked against 10-K {issuer.accession}, "
                         f"not the latest {source}: re-check them")

        if not count.classes:
            total = count.total if companyfacts is None else companyfacts
            origin = source if companyfacts is None else "SEC companyfacts"
            notes.append(f"shares_outstanding from {origin}; the {source} cover page gives one count "
                         f"for all classes (as of {count.as_of})")
            classes, problem = balance_sheet_classes(filing, not_classes)
            if problem or len(classes) > 1:
                return total, unknown(problem or f"{source} gives one cover-page count for {len(classes)} classes")
            return total, ShareClasses([], total, None, Decimal("1"))

        notes.append(
            f"shares_outstanding from {source} cover page (dei:EntityCommonStockSharesOutstanding "
            f"as of {count.as_of}), summed over {len(count.classes)} classes: "
            + " + ".join(f"{m} {v}" for m, v in count.classes)
        )
        weights = issuer.weights if issuer else {}
        classes = [ShareClass(m, v, weights.get(m)) for m, v in count.classes]
        detail = ShareClasses(classes, None, None, None)
        unweighted = [c.member for c in classes if c.weight is None]
        screened = issuer.tickers.get(ticker.upper()) if issuer else None
        if unweighted:
            detail.problem = f"no economic weight on file for {', '.join(unweighted)} (sharia_screener/data/share_classes.json)"
        elif screened is None:
            detail.problem = f"the class {ticker.upper()} trades is not on file (sharia_screener/data/share_classes.json)"
        else:
            detail.normalized = sum((c.shares * c.weight for c in classes), Decimal("0"))
            detail.screened_class, detail.screened_weight = screened, weights[screened]
            notes.append(f"normalized share count weights each class by its economic rights: {issuer.source}")
        return count.total, detail

    @staticmethod
    def _scope_parts(sec_fin: dict, notes: list, reasons: dict) -> tuple:
        """Finance leases and securities for the debt_scope and deposits_scope rulings.

        Each is added only to an SEC figure read at the same balance-sheet date.
        """
        parts = []
        for part, problem_key, notes_key in (
            ("finance_leases", "debt_problem", "debt_notes"),
            ("interest_bearing_securities", "securities_problem", "securities_notes"),
        ):
            notes.extend(sec_fin.get(notes_key) or [])
            if sec_fin.get(part) is None and sec_fin.get(problem_key):
                reasons[part] = sec_fin[problem_key]
            parts.append({part: sec_fin.get(part)})
        return parts[0], parts[1]

    def _balance_ranges(self, ticker: str, sec_fin: dict, notes: list) -> tuple:
        """Ranges for the balance-sheet figures SEC's data leaves unclear, by input name, and
        whether the debt read is all of the debt."""
        figures = sec_fin.get("balance_figures")
        unproven = sec_fin.get("debt_unproven")
        if not figures:
            return {}, not unproven
        ranges, complete = {}, not unproven
        no_debt = sec_fin.get("interest_bearing_debt") is None or bool(unproven)
        no_tangible = sec_fin.get("tangible_assets") is None
        no_securities = (sec_fin.get("interest_bearing_securities") is None
                         and sec_fin.get("cash_equivalents") is not None)
        if no_debt or no_tangible or no_securities:
            try:
                sheets = self.linkbases.balance_sheets(ticker, sec_fin["balance_sheet_date"])
            except UpstreamDataError as exc:
                sheets = []
                notes.append(f"the filing's balance-sheet structure could not be read ({exc}), so a range uses totals only")
            if unproven and figure_ranges.debt_is_complete(figures, sheets, sec_fin["debt_components"]):
                notes.append("interest_bearing_debt is complete: the filed balance sheet shows no other debt line")
                complete = True
            elif no_debt:
                found = unproven and {
                    "interest_bearing_debt": sec_fin["interest_bearing_debt"],
                    "borrowings_and_finance_leases": sum((v for _, v in sec_fin["debt_components"]), Decimal("0"))}
                ranges.update(figure_ranges.debt_range(figures, sheets, found) or {})
            if no_tangible:
                ranges["tangible_assets"] = figure_ranges.tangible_range(figures, sheets)
            if no_securities:
                ranges["interest_bearing_securities"] = figure_ranges.securities_range(figures, sheets)
        return {name: r for name, r in ranges.items() if r is not None}, complete

    def _income_range(self, ticker: str, bound: Optional[dict], segments: Optional[Decimal],
                      partial: bool) -> Optional[FigureRange]:
        """Non-permissible income when only a wider income line is reported.

        It holds all interest income only when the filed income statement has it as a line and
        no other line that may hold some, and it is a bound only before losses and expense,
        which the filer's own caption shows ("Interest income and other, net" is not).
        Prohibited revenue is added, and must be fully measured.
        """
        if not bound or not bound["strict"] or segments is None or partial:
            return None
        try:
            filing = self.filings.latest_filing(ticker)
            tags = bound["tag"].split(" + ")
            captions = [self.linkbases.captions(filing, tag) for tag in tags]
            if not all(figure_ranges.is_gross(names) for names in captions):
                return None
            statements = self.linkbases.income_statement_lines(filing, tags)
        except UpstreamDataError:
            return None
        if not statements or any(figure_ranges.other_interest_lines(lines, tags) for lines in statements):
            return None
        names = [name for group in captions for name in group]
        return FigureRange(segments, segments + bound["value"], (
            f"at least the prohibited segment revenue {segments}; at most that plus {bound['tag']} {bound['value']}, "
            f"which the filer calls {' / '.join(repr(n) for n in dict.fromkeys(names))}: "
            "no other line of the income statement may hold interest income"))

    @staticmethod
    def _interest_estimate(sec_fin: dict, segments: Optional[Decimal], partial: bool, securities,
                           notes: list) -> Optional[FigureRange]:
        """Non-permissible income, were all it held to earn the highest rate the Federal Reserve gives for each month."""
        held, problem = sec_fin.get("held") or (None, "")
        start, end = sec_fin.get("income_period_start"), sec_fin.get("income_period_end")
        if sec_fin.get("statement_currency") not in (None, "USD"):
            problem = "the statements are not in US dollars"
        elif segments is None or partial:
            problem = "the prohibited segment revenue is not fully measured"
        elif sec_fin.get("cash_equivalents") is None or securities is None:
            problem = "what the company holds is not fully known"
        most = None
        if held and not problem:
            unlisted = max(sec_fin["cash_equivalents"] + securities - held[max(held)], Decimal("0"))
            try:
                most = interest_estimate.most_earned(held, unlisted, start, end, interest_rates.highest)
            except UpstreamDataError as exc:
                problem = str(exc)
        if most is None:
            if problem:
                notes.append(f"interest income could not be estimated: {problem}")
            return None
        most = most.quantize(Decimal("1"), rounding=ROUND_UP)
        return FigureRange(segments, segments + most, (
            f"ESTIMATE, not a filed figure: interest income of {most}, were all cash and investments on its balance "
            f"sheets to earn the highest rate of each month from {start} to {end} (Federal Reserve H.15 release)"
            + (f", plus prohibited segment revenue {segments}" if segments else "")))

    def named_rights(self, ticker: str, financials: Financials) -> FigureRange:
        """Patents, brands, licenses and software at the balance-sheet date, for the tangible_scope that counts them."""
        nothing = FigureRange(Decimal("0"), None, "intangible assets are read from US 10-K and 10-Q filings only")
        if financials.statement_currency or financials.balance_sheet_date is None:
            return nothing
        try:
            filing, _ = self.filings.filing_for_period(ticker, financials.balance_sheet_date.isoformat())
        except UpstreamDataError as exc:
            return replace(nothing, why=f"the filing's intangible assets could not be read ({exc})")
        return named_rights.named_rights(filing) if filing else nothing

    def get_financials(self, ticker: str) -> Financials:
        try:
            sec_fin = self.sec.get_financials(ticker)
        except UpstreamDataError as exc:
            raise UpstreamDataError(f"SEC financials lookup failed for {ticker.upper()}: {exc}") from exc

        if not sec_fin.get("total_assets"):
            sec_fin = prospectus.latest(self.sec, ticker) or sec_fin
        filing_notes = filing_gaps.fill(ticker, sec_fin, self.filings)

        estimation_notes = list(sec_fin.get("filer_notes", [])) + filing_notes
        # Set by the market_cap_date ruling (market_cap_for); no official source gives today's.
        unknown_reasons = {"market_cap": "no official source publishes a price for the day of the screening"}

        as_filed = self.foreign.statements(ticker, sec_fin)
        sec_fin, rate = self.foreign.in_usd(as_filed)
        no_rate = rate is not None and rate.problem is not None
        if rate is not None:
            estimation_notes.append(rate.note())
        if sec_fin.get("debt_problem"):
            estimation_notes.append(f"SEC interest_bearing_debt unknown: {sec_fin['debt_problem']}")
        # Owner ruling 2026-12-23: no estimate decides a screen, so a statement figure SEC
        # does not give is unknown.
        interest_bearing_debt = sec_fin.get("interest_bearing_debt")
        total_income = sec_fin.get("total_income")
        total_assets = sec_fin.get("total_assets")
        tangible_assets = sec_fin.get("tangible_assets")
        outstanding_shares, share_classes = self._share_counts(
            ticker, sec_fin.get("shares_outstanding"), estimation_notes
        )
        as_of = sec_fin.get("as_of")
        if no_rate:
            # A US dollar price against amounts in another currency would be a wrong ratio, not an unknown one.
            outstanding_shares = None
            unknown_reasons.update(dict.fromkeys(("market_cap", "outstanding_shares"), rate.note()))

        estimation_notes.extend(sec_fin.get("tangible_assets_notes", []))

        # Estimate interest-bearing deposits using cash equivalents
        cash_equivalents = sec_fin.get("cash_equivalents")
        interest_bearing_deposits = cash_equivalents
        debt_components, deposit_components = self._scope_parts(sec_fin, estimation_notes, unknown_reasons)
        if cash_equivalents is not None:
            estimation_notes.append("interest_bearing_deposits estimated from cash and cash equivalents")
        else:
            unknown_reasons["interest_bearing_deposits"] = (
                "no cash and cash equivalents figure from SEC; deposits are unknown, not 0"
            )

        # Owner ruling 2026-12-17: interest income the filer does not report is unknown,
        # not 0, so without it non-permissible income stays unknown even when segment
        # revenue is found; that revenue is then only part of the total.
        # A filer with no companyfacts at all gives no detail: not reported.
        interest = sec_fin.get("interest_income_detail") or {"status": "not_reported", "value": None, "notes": []}
        interest_income = interest.get("value")
        estimation_notes.extend(f"interest_income: {n}" for n in interest["notes"])

        segment_estimate, segment_most = self._segment_revenue(
            ticker, sec_fin.get("income_period_end"), estimation_notes, sec_fin.get("statement_currency"),
            sec_fin.get("income_period_start")
        )
        if rate is not None and not no_rate:
            segment_estimate = currency.to_usd(segment_estimate, rate)
            segment_most = currency.to_usd(segment_most, rate)
        segments_partial = segment_most is None or segment_most > segment_estimate

        ranges, debt_complete = self._balance_ranges(ticker, as_filed, estimation_notes)
        ranges.update({name: FigureRange(*r) for name, r in (as_filed.get("ranges") or {}).items()})
        if rate is not None and not no_rate:
            ranges = {name: FigureRange(currency.to_usd(r.low, rate), currency.to_usd(r.high, rate), r.why)
                      for name, r in ranges.items()}
        if not debt_complete:
            interest_bearing_debt = None
            unknown_reasons["interest_bearing_debt"] = sec_fin["debt_unproven"]
            estimation_notes.append(f"SEC interest_bearing_debt unknown: {sec_fin['debt_unproven']}")
        non_permissible_income = None
        non_permissible_income_floor = None
        estimates = {}
        if interest_income is None:
            non_permissible_income_floor = segment_estimate or None
            reason = "the SEC filing reports no interest income, so it is unknown, not 0"
            if total_income is None:
                reason = sec_fin.get("income_problem") or "no annual income period was found, so no interest income could be read"
            bound = interest.get("upper_bound")
            income_range = self._income_range(ticker, bound, segment_estimate, segments_partial)
            if income_range:
                ranges["non_permissible_income"] = income_range
            elif bound and bound["strict"]:
                reason += (f"; {bound['tag']} {bound['value']} is an upper bound only and is not used: the filing does "
                           "not show that it holds all interest income, before losses and expense, with all prohibited "
                           "revenue measured")
            elif bound:
                reason += (f"; {bound['tag']} {bound['value']} is roughly an upper bound (net of investment expense) "
                           "only and is not used")
            if segment_estimate:
                reason += f"; prohibited segment revenue of {segment_estimate} is only part of the total"
            unknown_reasons["non_permissible_income"] = reason
            securities = sec_fin.get("interest_bearing_securities")
            if securities is None and "interest_bearing_securities" in ranges:
                securities = ranges["interest_bearing_securities"].high
            if interest["status"] == "not_reported" and total_income is not None:
                estimate = self._interest_estimate(sec_fin, segment_estimate, segments_partial, securities, estimation_notes)
                if estimate:
                    estimates["non_permissible_income"] = estimate
            coverage = "unknown"
        else:
            non_permissible_income = interest_income
            word = "reports 0" if interest["status"] == "reported_zero" else "includes SEC-reported"
            estimation_notes.append(
                f"non_permissible_income {word} interest income ({interest['tag']}, {interest['period']})"
            )
            if segment_estimate:
                non_permissible_income += segment_estimate
                estimation_notes.append("non_permissible_income includes prohibited SEC segment revenues")
            # Complete as far as the filing shows: a prohibited line inside a wider segment is never seen.
            coverage = "lower_bound" if segment_estimate is None or segments_partial else "complete"
            estimation_notes.append(f"non_permissible_income coverage: {coverage}" + (
                "" if coverage == "complete" else " (prohibited segment revenue not fully measured)"
            ))
            if segment_most is not None and segments_partial:
                # A minimum must not pass the check as if it were the whole amount.
                low, non_permissible_income = non_permissible_income, None
                why = (f"interest income {interest_income} plus prohibited segment revenue of at least {segment_estimate} "
                       f"and at most {segment_most}: the filing's segments overlap or also hold other business")
                ranges["non_permissible_income"] = FigureRange(low, interest_income + segment_most, why)
                unknown_reasons["non_permissible_income"] = why

        # For npi_denominator=revenue_plus_interest: interest income that revenue does not already hold.
        interest_outside_revenue = None
        if interest_income is None:
            unknown_reasons["interest_income_outside_revenue"] = "the SEC filing reports no interest income"
        elif interest["operating"]:
            unknown_reasons["interest_income_outside_revenue"] = (
                f"{interest['tag']} is operating interest, which may already be inside revenue"
            )
        else:
            interest_outside_revenue = interest_income

        balance_sheet_date = _statement_date(sec_fin.get("balance_sheet_date"))
        income_period_end = _statement_date(sec_fin.get("income_period_end"))
        if balance_sheet_date is None or (income_period_end is None and total_income is not None):
            # An undated figure could be any age, so the statements' age is unknown.
            balance_sheet_date = None
            unknown_reasons["statement_date"] = "the SEC statement behind a figure has no date"

        required = {
            "interest_bearing_debt": interest_bearing_debt,
            "total_income": total_income,
            "total_assets": total_assets,
            "tangible_assets": tangible_assets,
            "outstanding_shares": outstanding_shares,
            "as_of": as_of,
        }

        # Kept, not raised, so the result still shows every figure that was found.
        # Debt that may be only part of it was found: its check is unknown, and a check that
        # fails on another figure still decides the ruling.
        missing = [k for k, v in required.items()
                   if v is None and (k != "interest_bearing_debt" or debt_complete)
                   and not (no_rate and k == "outstanding_shares")]
        why = {
            **_missing_reasons(sec_fin),
            "outstanding_shares": share_classes.problem or "the SEC filing gives no share count",
        }
        unknown_reasons.update((name, why[name]) for name in missing)

        try:
            return Financials(
                market_cap=None,
                interest_bearing_debt=_decimal_or_none(interest_bearing_debt),
                interest_bearing_deposits=_decimal_or_none(interest_bearing_deposits),
                total_income=_decimal_or_none(total_income),
                non_permissible_income=_decimal_or_none(non_permissible_income),
                total_assets=_decimal_or_none(total_assets),
                tangible_assets=_decimal_or_none(tangible_assets),
                outstanding_shares=_decimal_or_none(outstanding_shares),
                as_of=as_of,
                balance_sheet_date=balance_sheet_date,
                income_period_start=_statement_date(sec_fin.get("income_period_start")),
                income_period_end=income_period_end,
                estimation_notes=estimation_notes,
                unknown_reasons=unknown_reasons,
                share_classes=share_classes,
                non_permissible_income_floor=_decimal_or_none(non_permissible_income_floor),
                prohibited_revenue_found=_decimal_or_none(segment_estimate) or Decimal("0"),
                debt_components=debt_components,
                deposit_components=deposit_components,
                non_permissible_income_coverage=coverage,
                interest_income_outside_revenue=interest_outside_revenue,
                statement_currency=rate.describe() if rate else {},
                missing_required=missing,
                ranges=ranges,
                estimates=estimates,
            )
        except Exception as exc:
            raise ValidationError(f"Invalid numeric data from unified provider for {ticker.upper()}") from exc

    def market_cap_for(self, ticker: str, method: str, financials: Financials, today: date) -> dict:
        """The market cap a market_cap_date ruling other than provider_current asks for, with its inputs."""
        converted = financials.statement_currency
        if converted.get("unknown_reason"):
            return {"method": method, "value": None, "unknown_reason": financials.unknown_reasons["market_cap"]}
        basis = self.foreign.market_cap(ticker, method, financials, today) or MarketCapSource(
            self.sec, self.filings, self.prices).market_cap(ticker, method, financials, today)
        return {**basis, "statement_currency": converted} if converted else basis
