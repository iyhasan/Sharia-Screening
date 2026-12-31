from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import List, Dict, Optional


@dataclass
class CompanyProfile:
    ticker: str
    name: str
    sector: str
    industry: str
    prohibited_activities: List[str] = field(default_factory=list)
    sic_code: str = ""
    cik: str = ""  # SEC CIK; "" when the source has none
    # Where the industry came from, one entry per source: {"from": ..., "sic": ...}
    # and/or {"from": ..., "label": ...}. Empty means sic_code and industry, "from" profile.
    industry_sources: List[dict] = field(default_factory=list)
    ein: str = ""  # US tax number; "" when the source has none


@dataclass
class ShareClass:
    member: str  # the filing's StatementClassOfStockAxis member
    shares: Decimal
    weight: Optional[Decimal] = None  # dividend and liquidation rights per share; None when unknown


@dataclass
class ShareClasses:
    """Per-class counts and the 'normalized' share count (owner ruling 2026-12-17).

    normalized weights each class by its economic rights, in units of the class with
    the smallest rights; it is None, with the reason in problem, when a weight or a
    class count is unknown. It never falls back to the equal-weight count.
    """
    classes: List[ShareClass]
    normalized: Optional[Decimal]
    screened_class: Optional[str]  # the class the screened ticker trades; None for a single class
    screened_weight: Optional[Decimal]
    problem: Optional[str] = None


@dataclass(frozen=True)
class FigureRange:
    """Where a figure that is unclear in the filing provably lies (owner ruling 2026-12-30)."""
    low: Decimal
    high: Optional[Decimal]  # None when no upper bound can be proved
    why: str  # what each end is, from the filed figures

    def __post_init__(self):
        if self.low < 0 or (self.high is not None and self.high < self.low):
            raise ValueError(f"not a range: {self.low} to {self.high}")

    def __add__(self, other: "FigureRange") -> "FigureRange":
        high = None if None in (self.high, other.high) else self.high + other.high
        return FigureRange(self.low + other.low, high, f"{self.why}; {other.why}")

    def plus(self, amount: Decimal, why: str = "") -> "FigureRange":
        high = None if self.high is None else self.high + amount
        return FigureRange(self.low + amount, high, self.why + (f"; {why}" if why else ""))


@dataclass
class Financials:
    # None means unknown: the input's screen is then unknown, never passed.
    market_cap: Optional[Decimal]
    interest_bearing_debt: Optional[Decimal]
    interest_bearing_deposits: Optional[Decimal]
    total_income: Optional[Decimal]
    non_permissible_income: Optional[Decimal]
    total_assets: Optional[Decimal]
    tangible_assets: Optional[Decimal]
    outstanding_shares: Optional[Decimal]
    as_of: Optional[str]
    estimation_notes: List[str] = field(default_factory=list)
    # Why each None input is unknown, keyed by input name.
    unknown_reasons: Dict[str, str] = field(default_factory=dict)
    share_classes: Optional[ShareClasses] = None
    # The known part of a non_permissible_income that is unknown (e.g. prohibited segment
    # revenue when interest income is not reported): enough to fail the screen, never to pass it.
    non_permissible_income_floor: Optional[Decimal] = None
    # The prohibited segment revenue already inside non_permissible_income, its floor or its
    # range; None when unknown, so that sales cited by a company review are not counted twice.
    prohibited_revenue_found: Optional[Decimal] = None
    # "complete" (interest income and the filing's segment revenue both measured),
    # "lower_bound" (some of it may be left out), "unknown", or "" when the provider does not say.
    non_permissible_income_coverage: str = ""
    # Interest income that is not inside total_income (revenue), for the revenue_plus_interest
    # denominator; None when unknown, with the reason in unknown_reasons under the same key.
    interest_income_outside_revenue: Optional[Decimal] = None
    # The statement dates the age check reads (as_of is free text). None means unknown,
    # which fails the check; income_period_end is None when not given apart from it.
    balance_sheet_date: Optional[date] = None
    income_period_end: Optional[date] = None
    # None when not given; a start less than a year before the end is a first year to date.
    income_period_start: Optional[date] = None
    # Parts the debt_scope and deposits_scope rulings add to interest_bearing_debt
    # (borrowings) and interest_bearing_deposits (cash): "finance_leases" and
    # "interest_bearing_securities". A part that is absent or None is unknown, and
    # unknown_reasons may say why under the same key.
    debt_components: Dict[str, Optional[Decimal]] = field(default_factory=dict)
    deposit_components: Dict[str, Optional[Decimal]] = field(default_factory=dict)
    # How amounts in another currency were turned into US dollars: the statements' currency, the
    # rate, its date and source. Empty when the statements are in US dollars.
    statement_currency: Dict[str, object] = field(default_factory=dict)
    # Figures the provider needs for any verdict and did not find. While one is unknown the
    # result is insufficient_data, even when a check on the figures found already fails.
    missing_required: List[str] = field(default_factory=list)
    # The range of a None input, by input name; also "interest_bearing_securities", and
    # "borrowings_and_finance_leases" for the debt_scope that counts leases. A None input
    # without one has no provable range.
    ranges: Dict[str, FigureRange] = field(default_factory=dict)
    # An estimate of a None input on an assumption the provider states, by input name: low is what is
    # known, high adds the estimated part. Used only by a ruling that allows it (undisclosed_interest).
    estimates: Dict[str, FigureRange] = field(default_factory=dict)


@dataclass
class ScreeningResult:
    ticker: str
    compliant: bool
    status: str
    reason_codes: List[str]
    ratios: Dict[str, Optional[Decimal]]
    wash_percentage: Optional[Decimal]
    wash_amount_per_share: Optional[Decimal]
    citations: List[str]
    report: str
    investor_wash_amount: Optional[Decimal] = None
    estimation_notes: List[str] = field(default_factory=list)
    methodologies: Dict[str, dict] = field(default_factory=dict)
    missing_inputs: List[str] = field(default_factory=list)
    industry_matches: List[dict] = field(default_factory=list)
    review_flags: List[str] = field(default_factory=list)
    screens: Dict[str, dict] = field(default_factory=dict)
    unknown_inputs: List[dict] = field(default_factory=list)
    # status, reason and, for status "maximum" only, maximum: the most that can be owed when
    # the exact amount is unknown. The wash_* fields hold exact amounts only.
    purification: dict = field(default_factory=dict)
    share_count_methods: Dict[str, object] = field(default_factory=dict)
    # How the two methods combine into the headline verdict; empty when no method ran.
    headline_basis: str = ""
    # Statement dates and their age at screening: balance_sheet_date, income_period_end,
    # screened_on, age_months, max_age_months.
    data_period: dict = field(default_factory=dict)
    # The rulebook version, the rulings profile ("custom" when thresholds were set
    # directly) and, per decision point, the variant used with its citations.
    methodology_version: str = ""
    profile: str = ""
    rulings: Dict[str, dict] = field(default_factory=dict)
    # As the provider gave it on Financials; "" when no financials were read.
    non_permissible_income_coverage: str = ""
    # The market cap the market-cap method divided by: method (the market_cap_date variant),
    # value, and its date or averaging window with the price and SEC share-count inputs;
    # value None with unknown_reason when it could not be computed.
    market_cap_basis: dict = field(default_factory=dict)
    # One entry per check of a deciding method that passed or failed on a range instead of an
    # exact figure: check, method, status, input, low, high, low_ratio, high_ratio, threshold, why.
    decided_from_range: List[dict] = field(default_factory=list)
    # The inputs a compliant result rests on that are estimates, not filed figures. Show it beside the result.
    estimated_inputs: List[str] = field(default_factory=list)
