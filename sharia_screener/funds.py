"""What a fund holds and how each stock in it screens. It gives no verdict on the fund. docs/ETFS.md."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Callable, Dict, List, Mapping, Optional, Union

from sharia_screener.datasources.fund_holdings import FundHoldings, FundReport, Holding, weights_agree
from sharia_screener.datasources.security_ids import SecurityIds
from sharia_screener.exceptions import ConfigurationError, ValidationError
from sharia_screener.market_cap_history import Unknown
from sharia_screener.models import ScreeningResult
from sharia_screener.providers.base import DataProvider
from sharia_screener.screening import ScreenEngine

STATUSES = ("compliant", "non_compliant", "unknown")
Ruling = Union[ScreeningResult, str]
KnownRulings = Union[Mapping[str, Ruling], Callable[[str], Optional[Ruling]]]

# Filed as common stock, but a right to a later payment or purchase, not a share of the company.
_NOT_A_SHARE = re.compile(r"\b(WARRANTS?|WTS|RIGHTS?|RTS)\b|.\bCVR\b")


@dataclass
class FundHolding:
    name: str
    kind: str  # "stock", "debt", "cash_fund", "derivative"...: fund_holdings._kind
    value: Optional[Decimal]
    weight: Optional[Decimal]  # percent of the fund's net assets
    filed_weight: Optional[Decimal]
    cusip: str = ""
    isin: str = ""
    ticker: str = ""
    cik: str = ""
    matched_by: str = ""
    status: str = ""  # one of STATUSES for a stock; "" for anything else, which is not screened
    reason: str = ""  # why the status is unknown
    reason_codes: List[str] = field(default_factory=list)
    on_loan: Optional[Decimal] = Decimal(0)  # value lent out; None when lent but not stated
    cash_collateral: bool = False
    notional: Optional[Decimal] = None


@dataclass
class FundResult:
    """Weights are percents of net assets. stocks, other_holdings and not_in_holdings add up to 100."""
    ticker: str
    name: str
    cik: str
    series_id: str
    report_date: date
    filed: date
    filing_url: str
    net_assets: Decimal
    holdings_count: int
    stocks: Dict[str, Decimal]  # weight per status
    other_holdings: Dict[str, Decimal]  # weight per kind
    holdings_weight: Decimal
    not_in_holdings: Decimal  # cash and receivables less liabilities; negative when these are larger
    cash: Optional[Decimal]  # the part of not_in_holdings the filing calls cash
    stocks_not_screened: int
    # True: every listed holding is a stock that passed. False: a stock in it failed.
    # None: neither can be said. Not a ruling on the fund.
    fully_compliant: Optional[bool]
    not_shown_compliant: List[str]  # what else, beside failed stocks, stands against fully_compliant
    on_loan: Optional[Decimal]  # weight lent out; None when the filing leaves an amount out
    cash_collateral: Decimal
    derivative_notional: Optional[Decimal]  # as a percent; None when a derivative gives none in US dollars
    notes: List[str]
    holdings: List[FundHolding]  # largest first
    rulings: Dict[str, ScreeningResult] = field(default_factory=dict)  # by ticker, for the stocks screened
