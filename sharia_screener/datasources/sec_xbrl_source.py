from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from decimal import Decimal
from typing import Optional

from sharia_screener.exceptions import ConfigurationError, UpstreamDataError

ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A"}

# Real (physical) assets for the tangible-asset screen; see docs/ESTIMATES.md section 3.
PROPERTY_TAGS = [
    "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
    "PropertyPlantAndEquipmentNet",
    "PublicUtilitiesPropertyPlantAndEquipmentNet",
    "FinanceLeaseRightOfUseAsset",
    "RealEstateInvestmentPropertyNet",
    "OilAndGasPropertyFullCostMethodNet",
    "OilAndGasPropertySuccessfulEffortMethodNet",
    "MineralPropertiesNet",
]
INVENTORY_TAGS = ["InventoryNet", "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"]
OPERATING_ROU_TAGS = ["OperatingLeaseRightOfUseAsset"]

# Interest income, read for revenue's annual period; docs/ESTIMATES.md section 2.
# Interest only: the figure. Operating interest may already be inside revenue.
INTEREST_TAGS = {"InvestmentIncomeInterest": False, "InterestIncomeOperating": True}
# Interest plus something else (dividends, other income): never below interest income.
# InvestmentIncomeNet is net of investment expense, so only roughly an upper bound.
INTEREST_UPPER_BOUND_TAGS = {
    "InvestmentIncomeInterestAndDividend": True,
    "InterestAndDividendIncomeOperating": True,
    "InterestAndOtherIncome": True,
    "InvestmentIncomeNet": False,
}
# One kind of interest income only: never above the whole.
INTEREST_PART_TAGS = ["InterestIncomeOther"]


class SecXbrlSource:
    TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"
    FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
    TIMEOUT_SECONDS = 30
    # OSError covers URLError, timeouts, ConnectionResetError and ssl.SSLError; HTTPException
    # covers IncompleteRead and RemoteDisconnected, which read() and urlopen() raise unwrapped.
    _NETWORK_ERRORS = (OSError, http.client.HTTPException)

    def __init__(self, user_agent: Optional[str] = None):
        user_agent = user_agent or os.getenv("SEC_USER_AGENT")
        if not user_agent:
            raise ConfigurationError(
                "SEC User-Agent is required. Provide sec_user_agent or set SEC_USER_AGENT."
            )
        self.user_agent = user_agent
        self._ticker_map = None

    def _fetch_text(self, url: str) -> str:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        try:
            with urllib.request.urlopen(req, timeout=self.TIMEOUT_SECONDS) as resp:
                body = resp.read()
        except self._NETWORK_ERRORS as exc:
            raise UpstreamDataError(f"SEC request failed: {url}") from exc
        try:
            return body.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UpstreamDataError(f"Invalid response from SEC (not UTF-8): {url}") from exc

    def _fetch_json(self, url: str) -> dict:
        try:
            return json.loads(self._fetch_text(url))
        except json.JSONDecodeError as exc:
            raise UpstreamDataError(f"Invalid JSON from SEC: {url}") from exc

    def _ticker_map_data(self) -> dict:
        if self._ticker_map is None:
            data = self._fetch_json(self.TICKER_MAP_URL)
            self._ticker_map = {
                item["ticker"].upper(): str(item["cik_str"]).zfill(10)
                for item in data.values()
            }
        return self._ticker_map

    def _get_cik(self, ticker: str) -> Optional[str]:
        return self._ticker_map_data().get(ticker.upper())

    def get_company_facts(self, ticker: str) -> Optional[dict]:
        cik = self._get_cik(ticker)
        if not cik:
            return None
        return self._fetch_json(self.FACTS_URL.format(cik=cik))

    def get_profile(self, ticker: str) -> Optional[dict]:
        cik = self._get_cik(ticker)
        if not cik:
            return None
        # The SIC classification is only in the submissions payload, not in companyfacts.
        submissions = self._fetch_json(self.SUBMISSIONS_URL.format(cik=cik))
        return {
            "name": submissions.get("name") or "",
            "industry": submissions.get("sicDescription") or "",
            "sic": str(submissions.get("sic") or ""),
            "cik": str(int(cik)),
            "sector": "",
        }

    def _select(self, facts: dict, tags: list[str], accept, unit: str = "USD") -> Optional[dict]:
        # Latest end wins; on an equal end the earlier tag in `tags`, then the later filing.
        # Differing values for the same tag, period and filing are inconsistent: no answer.
        best_key, best = None, []
        for rank, tag in enumerate(tags):
            for entry in facts.get(tag, {}).get("units", {}).get(unit, []):
                if entry.get("val") is None or not entry.get("end") or not accept(entry):
                    continue
                key = (entry["end"], -rank, entry.get("filed") or "")
                if best_key is None or key > best_key:
                    best_key, best = key, [entry]
                elif key == best_key:
                    best.append(entry)
        if not best or len({Decimal(str(e["val"])) for e in best}) > 1:
            return None
        return best[0]

    @staticmethod
    def _is_annual(entry: dict) -> bool:
        if entry.get("form") not in ANNUAL_FORMS or entry.get("fp") != "FY" or not entry.get("start"):
            return False
        try:
            days = (date.fromisoformat(entry["end"]) - date.fromisoformat(entry["start"])).days
        except ValueError:
            return False
        # 52/53-week fiscal years run 364 or 371 days.
        return 350 <= days <= 380

    def _instant(self, facts: dict, tags: list[str], on: Optional[str]) -> Optional[Decimal]:
        if on is None:
            return None
        entry = self._select(facts, tags, lambda e: not e.get("start") and e["end"] == on)
        return Decimal(str(entry["val"])) if entry else None

    def _interest_bearing_debt(self, facts: dict, on: Optional[str]) -> Optional[Decimal]:
        # Tag precedence (docs/ESTIMATES.md): LongTermDebt already includes
        # LongTermDebtCurrent, and DebtCurrent already includes both
        # LongTermDebtCurrent and ShortTermBorrowings.
        def at(tag):
            return self._instant(facts, [tag], on)

        long_term = at("LongTermDebt")
        lt_current = at("LongTermDebtCurrent")
        lt_noncurrent = at("LongTermDebtNoncurrent")
        if lt_noncurrent is None and long_term is not None and lt_current is not None:
            lt_noncurrent = long_term - lt_current

        debt_current = at("DebtCurrent")
        if debt_current is not None:
            # Without the non-current part, adding long-term debt would count its current portion twice.
            return None if lt_noncurrent is None else debt_current + lt_noncurrent

        if long_term is None and (lt_current is not None or lt_noncurrent is not None):
            long_term = (lt_current or Decimal("0")) + (lt_noncurrent or Decimal("0"))
        short_term = at("ShortTermBorrowings")
        if short_term is None:
            short_term = at("CommercialPaper")
        parts = [p for p in (long_term, short_term) if p is not None]
        return sum(parts, Decimal("0")) if parts else None

    def _tangible_assets(self, facts: dict, on: Optional[str]) -> tuple[Optional[Decimal], list[str]]:
        # Owner ruling 2026-12-17: real assets only; cash, receivables and net tangible
        # assets never count. docs/ESTIMATES.md section 3 gives each tag's meaning.
        # The property tags can overlap (PP&E often already holds finance-lease ROU or
        # mineral properties), so the largest one counts, never their sum: an understatement
        # can only fail a company, an overstatement could pass it.
        reported = {t: v for t in PROPERTY_TAGS if (v := self._instant(facts, [t], on)) is not None}
        if not reported:
            return None, ["tangible_assets unknown: no PP&E or other property tag at the balance-sheet date"]
        tag, prop = max(reported.items(), key=lambda kv: kv[1])
        parts = [f"{tag} {prop}"]
        notes = []
        for other, value in reported.items():
            if other != tag:
                notes.append(f"tangible_assets leaves out {other} {value}: it may already be inside {tag}")
        total = prop
        for label, tags in (("inventory", INVENTORY_TAGS), ("operating-lease ROU", OPERATING_ROU_TAGS)):
            value = self._instant(facts, tags, on)
            if value is None:
                dated = any(
                    not e.get("start") and e.get("end") == on
                    for t in tags for e in facts.get(t, {}).get("units", {}).get("USD", [])
                )
                if dated:
                    # Reported at that date with conflicting values: unknown, not none.
                    return None, [f"tangible_assets unknown: conflicting {label} figures at the balance-sheet date"]
                notes.append(f"tangible_assets: no {label} reported, counted as none")
                continue
            total += value
            parts.append(f"{label} {value}")
        notes.insert(0, "tangible_assets = real assets only: " + " + ".join(parts))
        return total, notes

    def _interest_income(self, facts: dict, start: str, end: str) -> dict:
        """Interest income for one annual period: reported, reported zero or not reported.

        Not reported stays unknown (owner ruling 2026-12-17). An upper bound or a known
        part is recorded beside it for the caller; neither is ever the value, except
        that a strict upper bound of 0 shows the interest income is 0.
        """
        def period(tag):
            entry = self._select(facts, [tag], lambda e: e.get("start") == start and e["end"] == end)
            return None if entry is None else Decimal(str(entry["val"]))

        exact = {t: v for t in INTEREST_TAGS if (v := period(t)) is not None}
        bounds = {t: v for t in INTEREST_UPPER_BOUND_TAGS if (v := period(t)) is not None}
        parts = {t: v for t in INTEREST_PART_TAGS if (v := period(t)) is not None}
        detail = {"status": "not_reported", "value": None, "tag": None, "operating": None,
                  "period": f"FY {start} to {end}", "upper_bound": None, "known_part": None, "notes": []}
        if exact:
            # Two interest-only tags may overlap, so the larger stands alone, never their sum.
            tag, value = max(exact.items(), key=lambda kv: kv[1])
            detail.update(value=value, tag=tag, operating=INTEREST_TAGS[tag],
                          status="reported_zero" if value == 0 else "reported")
            detail["notes"] += [f"{t} {v} also reported, not added: it may overlap {tag}"
                                for t, v in exact.items() if t != tag]
            return detail
        strict = {t: v for t, v in bounds.items() if INTEREST_UPPER_BOUND_TAGS[t]}
        if strict and min(strict.values()) == 0:
            tag = min(strict, key=strict.get)
            detail.update(value=Decimal("0"), tag=tag, operating=False, status="reported_zero")
            detail["notes"].append(f"{tag} is 0, and it includes all interest income, so interest income is 0")
            return detail
        if bounds:
            tag, value = min((strict or bounds).items(), key=lambda kv: kv[1])
            detail["upper_bound"] = {"tag": tag, "value": value, "strict": tag in strict}
        if parts:
            tag, value = max(parts.items(), key=lambda kv: kv[1])
            detail["known_part"] = {"tag": tag, "value": value}
        return detail

    def get_financials(self, ticker: str) -> dict:
        facts_payload = self.get_company_facts(ticker)
        if not facts_payload:
            return {}

        facts = facts_payload.get("facts", {}).get("us-gaap", {})

        revenue = self._select(
            facts,
            [
                "Revenues",
                "SalesRevenueNet",
                "RevenueFromContractWithCustomerExcludingAssessedTax",
            ],
            self._is_annual,
        )
        total_income = Decimal(str(revenue["val"])) if revenue else None
        fy_start = revenue["start"] if revenue else None
        fy_end = revenue["end"] if revenue else None

        # Every balance-sheet figure is read at one date: the latest Assets instant,
        # which may not precede the annual income period.
        assets = self._select(
            facts,
            ["Assets"],
            lambda e: not e.get("start") and (fy_end is None or e["end"] >= fy_end),
        )
        balance_date = assets["end"] if assets else None
        total_assets = Decimal(str(assets["val"])) if assets else None
        tangible_assets, tangible_notes = self._tangible_assets(facts, balance_date)
        cash = self._instant(facts, ["CashAndCashEquivalentsAtCarryingValue"], balance_date)

        interest_bearing_debt = self._interest_bearing_debt(facts, balance_date)

        # A cover-page fact: in the dei taxonomy, dated after the balance sheet.
        shares = self._select(
            facts_payload.get("facts", {}).get("dei", {}),
            ["EntityCommonStockSharesOutstanding"],
            lambda e: not e.get("start") and (balance_date is None or e["end"] >= balance_date),
            unit="shares",
        )
        shares_outstanding = Decimal(str(shares["val"])) if shares else None

        interest = self._interest_income(facts, fy_start, fy_end) if revenue else None

        periods = []
        if balance_date:
            periods.append(f"balance sheet {balance_date}")
        if revenue:
            periods.append(f"income FY {fy_start} to {fy_end}")
        as_of = "; ".join(periods) or None

        return {
            "total_income": total_income,
            "total_assets": total_assets,
            "tangible_assets": tangible_assets,
            "tangible_assets_notes": tangible_notes,
            "interest_bearing_debt": interest_bearing_debt,
            "cash_equivalents": cash,
            "shares_outstanding": shares_outstanding,
            "interest_income_detail": interest,
            "as_of": as_of,
            "balance_sheet_date": balance_date,
            "income_period_end": fy_end,
        }

    def get_revenue_segments(self, ticker: str) -> list[dict]:
        cik = self._get_cik(ticker)
        if not cik:
            return []

        submissions = self._fetch_json(self.SUBMISSIONS_URL.format(cik=cik))
        recent = submissions.get("filings", {}).get("recent", {})
        form_list = recent.get("form", [])
        accession_list = recent.get("accessionNumber", [])
        primary_doc_list = recent.get("primaryDocument", [])

        # pick latest 10-K/10-Q
        accession = None
        primary_doc = None
        for form, acc, doc in zip(form_list, accession_list, primary_doc_list):
            if form in {"10-K", "10-Q"}:
                accession = acc
                primary_doc = doc
                break
        if not accession or not primary_doc:
            return []

        accession_nodash = accession.replace("-", "")
        base_url = f"https://data.sec.gov/Archives/edgar/data/{int(cik)}/{accession_nodash}/"

        # try primary doc as instance; if not XML, bail
        if not primary_doc.endswith((".xml", ".xbrl")):
            return []

        xbrl_text = self._fetch_text(base_url + primary_doc)

        # parse XML
        try:
            root = ET.fromstring(xbrl_text)
        except ET.ParseError as exc:
            raise UpstreamDataError("SEC XBRL instance could not be parsed") from exc
        ns = {
            "xbrli": "http://www.xbrl.org/2003/instance",
            "xbrldi": "http://xbrl.org/2006/xbrldi",
        }

        # map context id -> (end_date, segment_names)
        context_map = {}
        for context in root.findall("xbrli:context", ns):
            ctx_id = context.attrib.get("id")
            period = context.find("xbrli:period", ns)
            end_date = None
            if period is not None:
                end_el = period.find("xbrli:endDate", ns)
                if end_el is not None and end_el.text:
                    end_date = end_el.text

            segment_names = []
            segment = context.find("xbrli:entity/xbrli:segment", ns)
            if segment is not None:
                for member in segment.findall("xbrldi:explicitMember", ns):
                    if member.text:
                        segment_names.append(member.text.split(":")[-1].replace("Member", ""))

            context_map[ctx_id] = (end_date, segment_names)

        # collect revenue facts with segments
        revenue_tags = {
            "Revenues",
            "SalesRevenueNet",
            "RevenueFromContractWithCustomerExcludingAssessedTax",
        }

        segments = {}
        latest_date = None

        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            if tag not in revenue_tags:
                continue
            ctx = elem.attrib.get("contextRef")
            if not ctx or ctx not in context_map:
                continue
            end_date, segs = context_map[ctx]
            if not segs or end_date is None:
                continue
            try:
                val = Decimal(elem.text)
            except Exception:
                continue

            if latest_date is None or end_date > latest_date:
                latest_date = end_date
                segments = {}

            if end_date == latest_date:
                for seg in segs:
                    segments[seg] = segments.get(seg, Decimal("0")) + val

        return [{"name": k, "revenue": float(v)} for k, v in segments.items()]
