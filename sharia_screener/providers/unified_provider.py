from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Optional

from sharia_screener.exceptions import UpstreamDataError, ValidationError
from sharia_screener.models import CompanyProfile, Financials, ShareClass, ShareClasses
from sharia_screener.providers.base import DataProvider
from sharia_screener.screening import PROHIBITED_KEYWORDS, matches_keyword
from sharia_screener.datasources.yfinance_source import YFinanceSource
from sharia_screener.datasources.market_cap_source import MarketCapSource
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.datasources.sec_filing_source import (
    SecFilingSource,
    balance_sheet_classes,
    cover_share_count,
    revenue_by_axis,
)
from sharia_screener.datasources.share_classes import issuer_classes


def _decimal_or_none(value) -> Optional[Decimal]:
    return None if value is None else Decimal(str(value))


BALANCE_SHEET_FIELDS = ("interest_bearing_debt", "total_assets", "tangible_assets", "cash_equivalents")


def _member_words(member: str) -> str:
    """'brka:InsuranceCorporateAndOtherMember' -> 'Insurance Corporate And Other', for keyword matching."""
    name = member.split(":")[-1]
    name = name[: -len("Member")] if name.endswith("Member") else name
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name)


def _oldest_date(dates: list) -> Optional[date]:
    """The oldest of the statement dates behind the figures used; None if any is unknown."""
    if not dates or None in dates:
        return None
    return min(date.fromisoformat(d) for d in dates)


class UnifiedProvider(DataProvider):
    """
    Single provider that combines multiple data sources (SEC XBRL + yfinance)
    and applies documented estimation heuristics when direct values are unavailable.
    """

    def __init__(self, sec_user_agent: Optional[str] = None, segment_rules: Optional[dict] = None):
        self.sec = SecXbrlSource(user_agent=sec_user_agent)
        self.filings = SecFilingSource(self.sec)
        self.yf = YFinanceSource()
        self.segment_rules = segment_rules or {}

    def get_company_profile(self, ticker: str) -> CompanyProfile:
        try:
            sec_profile = self.sec.get_profile(ticker) or {}
        except UpstreamDataError as exc:
            raise UpstreamDataError(f"SEC profile lookup failed for {ticker.upper()}: {exc}") from exc
        yf_profile = self.yf.get_profile(ticker) or {}

        name = sec_profile.get("name") or yf_profile.get("name") or ""
        if not name:
            raise UpstreamDataError(f"No profile data found for {ticker.upper()}", missing_inputs=["name"])

        # SEC SIC codes and Yahoo industries each miss some prohibited businesses
        # (a casino operator can be filed under SIC "Hotels & Motels"), so screen both.
        industries = []
        for value in (sec_profile.get("industry"), yf_profile.get("industry")):
            if value and value not in industries:
                industries.append(value)
        # Kept per source so the result can say which source decided the industry.
        industry_sources = []
        if sec_profile.get("sic") or sec_profile.get("industry"):
            industry_sources.append({
                "from": "SEC submissions (sic, sicDescription)",
                "sic": sec_profile.get("sic") or "",
                "label": sec_profile.get("industry") or "",
            })
        if yf_profile.get("industry"):
            field = yf_profile.get("industry_field") or "industry"
            industry_sources.append({"from": f"Yahoo Finance ({field})", "label": yf_profile["industry"]})
        sector = yf_profile.get("sector") or ""
        if not sector and not industries:
            raise UpstreamDataError(
                f"No sector or industry classification for {ticker.upper()}; "
                "the prohibited activity screen cannot be applied",
                missing_inputs=["sector", "industry"],
            )

        return CompanyProfile(
            ticker=ticker.upper(),
            name=name,
            sector=sector,
            industry="; ".join(industries),
            prohibited_activities=[],
            sic_code=sec_profile.get("sic") or "",
            cik=sec_profile.get("cik") or "",
            industry_sources=industry_sources,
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
            if not matches_keyword(seg["name"], allowed) and matches_keyword(seg["name"], prohibited)
        ]

    def _estimate_non_permissible_from_segments(self, segments: list[dict]) -> Decimal:
        return sum((Decimal(str(seg["revenue"])) for seg in self._prohibited_segments(segments)), Decimal("0"))

    def _segment_revenue(self, ticker: str, period_end: Optional[str], notes: list[str]) -> tuple[Optional[Decimal], bool]:
        """Prohibited revenue in the latest 10-K's segment and product axes (None when none were
        read), and whether some of it may be left out.

        Axes are never added together: each is a split of the same revenue, so the largest
        prohibited amount found on one axis stands. Within an axis whose members do not add
        up to total revenue (members may nest), only the largest prohibited member counts.
        """
        try:
            filing = self.filings.latest_annual_filing(ticker)
        except UpstreamDataError as exc:
            notes.append(f"segment revenue: SEC annual filing could not be read ({exc})")
            return None, True
        if filing is None or filing.report_date != period_end:
            notes.append("segment revenue: no SEC annual filing for the income period, so none was read")
            return None, True
        source = f"SEC {filing.form} {filing.accession}"
        totals, axes = revenue_by_axis(filing)
        if not axes:
            notes.append(f"segment revenue: {source} reports no revenue by business segment or product")
            return None, True
        best, found, bundled, nested = Decimal("0"), [], set(), False
        for axis, members in axes.items():
            matched = self._prohibited_segments([{"name": _member_words(m), "revenue": v} for m, v in members.items()])
            # "Insurance And Other" (Berkshire) also holds unnamed businesses, so none of it is counted.
            bundled.update(seg["name"] for seg in matched if matches_keyword(seg["name"], ["other"]))
            matched = [seg for seg in matched if seg["name"] not in bundled]
            values = [seg["revenue"] for seg in matched]
            partition = sum(members.values()) in totals
            amount = sum(values, Decimal("0")) if partition else max(values, default=Decimal("0"))
            if amount > best:
                nested = len(values) > 1 and not partition
                best, found = amount, [f"{axis}: " + ", ".join(f"{seg['name']} {seg['revenue']}" for seg in matched)]
        notes.append(f"segment revenue read from {source} ({', '.join(sorted(axes))}); prohibited: "
                     + ("; ".join(found) if found else "none"))
        if bundled:
            notes.append(f"segment revenue: {', '.join(sorted(bundled))}: each names a prohibited activity together "
                         "with others, so none of it is counted")
        return best, bool(bundled) or nested

    def _share_counts(self, ticker: str, companyfacts: Optional[Decimal], notes: list[str]):
        """The equal-weight count (None leaves it to Yahoo) and the per-class detail.

        companyfacts drops dimensioned facts, so for a filer that tags one class without a
        dimension it keeps just that class. Its count is used only when the latest annual
        filing shows one undimensioned cover-page count; per-class counts come from the filing.
        """
        def unknown(problem):
            return ShareClasses([], None, None, None, problem)

        try:
            filing = self.filings.latest_annual_filing(ticker)
        except UpstreamDataError as exc:
            notes.append(f"shares_outstanding: SEC annual filing could not be read ({exc})")
            return None, unknown("no SEC annual filing could be read")
        if filing is None:
            notes.append("shares_outstanding: no SEC annual filing with an XBRL instance")
            return None, unknown("no SEC annual filing with an XBRL instance")
        issuer = issuer_classes(filing.cik)
        not_classes = issuer.not_classes if issuer else frozenset()
        count = cover_share_count(filing, not_classes)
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
    def _scope_parts(sec_fin: dict, from_yahoo: set, notes: list, reasons: dict) -> tuple:
        """Finance leases and securities for the debt_scope and deposits_scope rulings.

        Each is added only to an SEC figure read at the same balance-sheet date, never to Yahoo's.
        """
        parts = []
        for field, part, problem_key, notes_key in (
            ("interest_bearing_debt", "finance_leases", "debt_problem", "debt_notes"),
            ("cash_equivalents", "interest_bearing_securities", "securities_problem", "securities_notes"),
        ):
            if field in from_yahoo:
                reasons[part] = f"{field} is from Yahoo Finance, so the SEC {part.replace('_', ' ')} are not added to it"
                parts.append({part: None})
                continue
            notes.extend(sec_fin.get(notes_key) or [])
            if sec_fin.get(part) is None and sec_fin.get(problem_key):
                reasons[part] = sec_fin[problem_key]
            parts.append({part: sec_fin.get(part)})
        return parts[0], parts[1]

    def get_financials(self, ticker: str) -> Financials:
        try:
            sec_fin = self.sec.get_financials(ticker)
        except UpstreamDataError as exc:
            raise UpstreamDataError(f"SEC financials lookup failed for {ticker.upper()}: {exc}") from exc

        yf_fin = self.yf.get_financials(ticker)
        yf_market = self.yf.get_market_data(ticker)

        estimation_notes = []
        from_yahoo = set()

        # A reported SEC 0 is a real figure, so fall back only on None, and say so:
        # Yahoo's latest statement may cover a different period than the SEC as_of.
        def sec_or_yahoo(field, yahoo):
            value = sec_fin.get(field)
            if value is not None:
                return value
            value = yahoo.get(field)
            if value is not None:
                from_yahoo.add(field)
                estimation_notes.append(
                    f"{field} taken from Yahoo Finance (no SEC figure); its period may differ from as_of"
                )
            return value

        market_cap = yf_market.get("market_cap")
        if sec_fin.get("debt_problem"):
            estimation_notes.append(f"SEC interest_bearing_debt unknown: {sec_fin['debt_problem']}")
        interest_bearing_debt = sec_or_yahoo("interest_bearing_debt", yf_fin)
        total_income = sec_or_yahoo("total_income", yf_fin)
        total_assets = sec_or_yahoo("total_assets", yf_fin)
        tangible_assets = sec_or_yahoo("tangible_assets", yf_fin)
        outstanding_shares, share_classes = self._share_counts(
            ticker, sec_fin.get("shares_outstanding"), estimation_notes
        )
        if outstanding_shares is None:
            # Not sec_or_yahoo: _share_counts already set companyfacts aside, as it may count one class only.
            outstanding_shares = yf_market.get("shares_outstanding")
            if outstanding_shares is not None:
                estimation_notes.append(
                    "shares_outstanding taken from Yahoo Finance (no SEC figure); its period may differ from as_of"
                )
        as_of = sec_fin.get("as_of")

        # How the figure was built, and on a Yahoo fallback why SEC gave none.
        estimation_notes.extend(sec_fin.get("tangible_assets_notes", []))
        if sec_fin.get("tangible_assets") is None:
            estimation_notes.extend(yf_fin.get("tangible_assets_notes", []))

        if market_cap is not None and as_of:
            estimation_notes.append(f"market cap is current; financials as of {as_of}")

        # Estimate interest-bearing deposits using cash equivalents
        cash_equivalents = sec_or_yahoo("cash_equivalents", yf_fin)
        interest_bearing_deposits = cash_equivalents
        unknown_reasons = {}
        debt_components, deposit_components = self._scope_parts(sec_fin, from_yahoo, estimation_notes, unknown_reasons)
        if cash_equivalents is not None:
            estimation_notes.append("interest_bearing_deposits estimated from cash and cash equivalents")
        else:
            unknown_reasons["interest_bearing_deposits"] = (
                "no cash and cash equivalents figure from SEC or Yahoo Finance; deposits are unknown, not 0"
            )

        # Owner ruling 2026-12-17: interest income the filer does not report is unknown,
        # not 0, so without it non-permissible income stays unknown even when segment
        # revenue is found; that revenue is then only part of the total.
        # A filer with no companyfacts at all gives no detail: not reported.
        interest = sec_fin.get("interest_income_detail") or {"status": "not_reported", "value": None, "notes": []}
        interest_income = interest.get("value")
        estimation_notes.extend(f"interest_income: {n}" for n in interest["notes"])

        segment_estimate, segments_partial = self._segment_revenue(
            ticker, sec_fin.get("income_period_end"), estimation_notes
        )

        non_permissible_income = None
        non_permissible_income_floor = None
        if interest_income is None:
            non_permissible_income_floor = segment_estimate or None
            reason = "the SEC filing reports no interest income, so it is unknown, not 0"
            bound = interest.get("upper_bound")
            if bound:
                kind = "an upper bound" if bound["strict"] else "roughly an upper bound (net of investment expense)"
                reason += f"; {bound['tag']} {bound['value']} is {kind} only and is not used"
            if segment_estimate:
                reason += f"; prohibited segment revenue of {segment_estimate} is only part of the total"
            unknown_reasons["non_permissible_income"] = reason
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

        # For npi_denominator=revenue_plus_interest: interest income that revenue does not already hold.
        interest_outside_revenue = None
        if "total_income" in from_yahoo:
            unknown_reasons["interest_income_outside_revenue"] = (
                "revenue is from Yahoo Finance and interest income from SEC, so their periods may differ"
            )
        elif interest_income is None:
            unknown_reasons["interest_income_outside_revenue"] = "the SEC filing reports no interest income"
        elif interest["operating"]:
            unknown_reasons["interest_income_outside_revenue"] = (
                f"{interest['tag']} is operating interest, which may already be inside revenue"
            )
        else:
            interest_outside_revenue = interest_income

        # A Yahoo figure brings its own statement's date into the age check.
        balance_dates = []
        if any(sec_fin.get(f) is not None for f in BALANCE_SHEET_FIELDS):
            balance_dates.append(sec_fin.get("balance_sheet_date"))
        if from_yahoo.intersection(BALANCE_SHEET_FIELDS):
            balance_dates.append(yf_fin.get("balance_sheet_date"))
        income_dates = []
        if sec_fin.get("total_income") is not None:
            income_dates.append(sec_fin.get("income_period_end"))
        if "total_income" in from_yahoo:
            income_dates.append(yf_fin.get("income_period_end"))
        balance_sheet_date = _oldest_date(balance_dates)
        income_period_end = _oldest_date(income_dates)
        if balance_sheet_date is None or income_period_end is None:
            # An undated figure could be any age, so the statements' age is unknown.
            balance_sheet_date = None
            unknown_reasons["statement_date"] = "the SEC or Yahoo Finance statement behind a figure has no date"

        required = {
            "market_cap": market_cap,
            "interest_bearing_debt": interest_bearing_debt,
            "total_income": total_income,
            "total_assets": total_assets,
            "tangible_assets": tangible_assets,
            "outstanding_shares": outstanding_shares,
            "as_of": as_of,
        }

        missing = [k for k, v in required.items() if v is None]
        if missing:
            raise UpstreamDataError(
                f"Missing required unified provider data for {ticker.upper()}: {', '.join(missing)}",
                missing_inputs=missing,
            )

        try:
            return Financials(
                market_cap=Decimal(str(market_cap)),
                interest_bearing_debt=Decimal(str(interest_bearing_debt)),
                interest_bearing_deposits=_decimal_or_none(interest_bearing_deposits),
                total_income=Decimal(str(total_income)),
                non_permissible_income=_decimal_or_none(non_permissible_income),
                total_assets=Decimal(str(total_assets)),
                tangible_assets=Decimal(str(tangible_assets)),
                outstanding_shares=Decimal(str(outstanding_shares)),
                as_of=str(as_of),
                balance_sheet_date=balance_sheet_date,
                income_period_end=income_period_end,
                estimation_notes=estimation_notes,
                unknown_reasons=unknown_reasons,
                share_classes=share_classes,
                non_permissible_income_floor=_decimal_or_none(non_permissible_income_floor),
                debt_components=debt_components,
                deposit_components=deposit_components,
                non_permissible_income_coverage=coverage,
                interest_income_outside_revenue=interest_outside_revenue,
            )
        except Exception as exc:
            raise ValidationError(f"Invalid numeric data from unified provider for {ticker.upper()}") from exc

    def market_cap_for(self, ticker: str, method: str, financials: Financials, today: date) -> dict:
        """The market cap a market_cap_date ruling other than provider_current asks for, with its inputs."""
        return MarketCapSource(self.sec, self.filings, self.yf).market_cap(ticker, method, financials, today)
