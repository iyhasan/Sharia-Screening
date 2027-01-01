from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from datetime import date
from decimal import Decimal
from typing import Optional

from sharia_screener.datasources import balance_sheet, currency, interest_estimate
from sharia_screener.datasources.kept_files import HOUR, KeptFiles, complete, place
from sharia_screener.datasources.predecessors import predecessor_of, with_predecessor
from sharia_screener.exceptions import ConfigurationError, UpstreamDataError

# Annual reports of foreign companies: 20-F, and 40-F for some Canadian ones.
FOREIGN_ANNUAL_FORMS = {"20-F", "20-F/A", "20-FT", "20-FT/A", "40-F", "40-F/A", "40-FT", "40-FT/A"}
# A foreign company may furnish its full-year statements on a 6-K before the annual report
# (Canadian National); companyfacts then keeps them under that form.
FULL_YEAR_FORMS = {"6-K", "6-K/A"}
QUARTERLY_FORMS = {"10-Q", "10-Q/A"}
# Owner ruling 2026-12-31: a company with no annual report yet is read for its year to date,
# at least six months of it (26 weeks, or 177 days for HONA's first half), never scaled up.
YEAR_TO_DATE_DAYS = (175, 349)
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "10-KT/A"} | FOREIGN_ANNUAL_FORMS

# Total revenue; on an equal period end the earlier tag wins. docs/ESTIMATES.md section 4.
REVENUE_TAGS = [
    "Revenues",
    "RegulatedAndUnregulatedOperatingRevenue",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
]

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
    # GM's own property: the vehicles it leases out are another line.
    "PropertyPlantAndEquipmentExcludingLessorAssetUnderOperatingLeaseAfterAccumulatedDepreciation",
]
INVENTORY_TAGS = ["InventoryNet", "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"]
# Homebuilders' land and houses for sale, each a total of the parts below.
REAL_ESTATE_INVENTORY_TAGS = ["InventoryRealEstate", "InventoryOperativeBuilders"]
# Parts alone show that there is inventory, but not how much.
REAL_ESTATE_INVENTORY_PARTS = [
    "InventoryHomesUnderConstruction", "InventoryRealEstateLandAndLandDevelopmentCosts",
    "InventoryLandHeldForDevelopmentAndSale", "InventoryLandHeldForSale", "InventoryOperativeBuildersOther",
]
OPERATING_ROU_TAGS = ["OperatingLeaseRightOfUseAsset"]

# Interest income, read for revenue's annual period; docs/ESTIMATES.md section 2.
# Interest only: the figure. Operating interest may already be inside revenue.
# InterestIncomeOther is interest "classified as other" (Alphabet's whole interest line).
INTEREST_TAGS = {"InvestmentIncomeInterest": False, "InterestIncomeOther": False, "InterestIncomeOperating": True}
# Interest plus something else (dividends, other income): never below interest income.
# InvestmentIncomeNet is net of investment expense, so only roughly an upper bound.
INTEREST_UPPER_BOUND_TAGS = {
    "InvestmentIncomeInterestAndDividend": True,
    "InterestAndDividendIncomeOperating": True,
    "InterestAndOtherIncome": True,
    "InvestmentIncomeNet": False,
}


def months_of(start: str, end: str) -> int:
    return round(((date.fromisoformat(end) - date.fromisoformat(start)).days + 1) / 30.4375)


class SecXbrlSource:
    TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"
    FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
    TIMEOUT_SECONDS = 30
    LIST_SECONDS = 60
    FACTS_MAX_AGE = 24 * HOUR
    # OSError covers URLError, timeouts, ConnectionResetError and ssl.SSLError; HTTPException
    # covers IncompleteRead and RemoteDisconnected, which read() and urlopen() raise unwrapped.
    _NETWORK_ERRORS = (OSError, http.client.HTTPException)

    def __init__(self, user_agent: Optional[str] = None, kept: Optional[KeptFiles] = None):
        user_agent = user_agent or os.getenv("SEC_USER_AGENT")
        if not user_agent:
            raise ConfigurationError(
                "SEC User-Agent is required. Provide sec_user_agent or set SEC_USER_AGENT."
            )
        self.user_agent = user_agent
        self._ticker_map = None
        self._company_facts = None
        self.kept = kept or KeptFiles()
        self._list = None

    def _fetch_bytes(self, url: str) -> bytes:
        if url.startswith(self.SUBMISSIONS_URL.split("{")[0]):
            # One screening reads a company's list of filings several times.
            if self._list is None or self._list[0] != url or time.monotonic() - self._list[1] > self.LIST_SECONDS:
                self._list = url, time.monotonic(), self._download(url)
            return self._list[2]
        name, max_age = place(url)
        kept = self.kept.read(name, max_age) if name else None
        if kept is not None:
            return kept
        body = self._download(url)
        if name and complete(name, body):
            self.kept.keep(name, body)
        return body

    def _download(self, url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        try:
            with urllib.request.urlopen(req, timeout=self.TIMEOUT_SECONDS) as resp:
                return resp.read()
        except self._NETWORK_ERRORS as exc:
            raise UpstreamDataError(f"SEC request failed: {url}") from exc

    def _fetch_text(self, url: str) -> str:
        try:
            return self._fetch_bytes(url).decode("utf-8")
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
        # Kept for one company at a time: a screening asks several times, and a large filer's facts are megabytes.
        if self._company_facts is None or self._company_facts[0] != cik:
            self._company_facts = cik, self._load_company_facts(cik)
        return self._company_facts[1]

    def _load_company_facts(self, cik: str) -> dict:
        from sharia_screener.datasources.newest_reports import with_newest_reports  # it reads filings through this class

        payload = with_newest_reports(self._facts_of(cik), self, cik)
        link = predecessor_of(cik)
        if link is None or self._files_annual_reports(payload):
            return payload
        return with_predecessor(payload, self._facts_of(link.cik), link, ANNUAL_FORMS)

    def _facts_of(self, cik: str) -> dict:
        """The SEC's figures for a company, downloaded again once it files anything new, and daily."""
        newest = self._newest_filing(cik)
        name = f"companyfacts/{cik}-{newest}.json"
        kept = self.kept.read(name, self.FACTS_MAX_AGE) if newest else None
        if kept is not None:
            return json.loads(kept)
        facts = self._fetch_json(self.FACTS_URL.format(cik=cik))
        if newest:
            self.kept.keep(name, json.dumps(facts).encode())
            self.kept.drop_others(name, f"{cik}-")
        return facts

    def _newest_filing(self, cik: str) -> Optional[str]:
        """The latest filing with figures in it; insiders' trades and the like leave the figures as they are."""
        recent = self._fetch_json(self.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {})
        return next((a for a, tagged in zip(recent.get("accessionNumber", []), recent.get("isXBRL", [])) if tagged), None)

    @staticmethod
    def _files_annual_reports(payload: dict) -> bool:
        assets = payload.get("facts", {}).get("us-gaap", {}).get("Assets", {}).get("units", {}).get("USD", [])
        return any(e.get("form") in ANNUAL_FORMS for e in assets)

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
            "ein": str(submissions.get("ein") or ""),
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
        if entry.get("form") not in ANNUAL_FORMS | FULL_YEAR_FORMS or entry.get("fp") != "FY" or not entry.get("start"):
            return False
        try:
            days = (date.fromisoformat(entry["end"]) - date.fromisoformat(entry["start"])).days
        except ValueError:
            return False
        # 52/53-week fiscal years run 364 or 371 days.
        return 350 <= days <= 380

    def _year_to_date(self, facts: dict) -> tuple[Optional[dict], Optional[str]]:
        """Revenue for the year so far from the latest 10-Q of a company with no annual report, or why there is none."""
        def days(e):
            return (date.fromisoformat(e["end"]) - date.fromisoformat(e["start"])).days

        entries = [e for units in facts.values() for e in units.get("units", {}).get("USD", [])]
        if any(e.get("form") in ANNUAL_FORMS for e in entries):
            return None, None
        ends = [e["end"] for e in entries if e.get("form") in QUARTERLY_FORMS and e.get("end")]
        periods = [e for t in REVENUE_TAGS for e in facts.get(t, {}).get("units", {}).get("USD", [])
                   if e.get("form") in QUARTERLY_FORMS and e.get("start") and e.get("end") == max(ends)]
        if not periods:
            return None, None
        start = min(e["start"] for e in periods)
        longest = days({"start": start, "end": max(ends)})
        if longest < YEAR_TO_DATE_DAYS[0]:
            return None, (f"no annual report is filed yet, and the latest 10-Q gives income for only {months_of(start, max(ends))} "
                          "months; at least 6 are needed")
        if longest > YEAR_TO_DATE_DAYS[1]:
            return None, None
        return self._select(facts, REVENUE_TAGS, lambda e: e in periods and e["start"] == start), None

    def _instant(self, facts: dict, tags: list[str], on: Optional[str]) -> Optional[Decimal]:
        if on is None:
            return None
        entry = self._select(facts, tags, lambda e: not e.get("start") and e["end"] == on)
        return Decimal(str(entry["val"])) if entry else None

    @staticmethod
    def _dated(facts: dict, tag: str, on: Optional[str]) -> bool:
        return any(not e.get("start") and e.get("end") == on
                   for e in facts.get(tag, {}).get("units", {}).get("USD", []))

    def _interest_bearing_debt(self, facts: dict, on: Optional[str]) -> balance_sheet.Debt:
        # The tag table and its rules: data/balance_sheet_tags.json, docs/ESTIMATES.md section 4b.
        if on is None:
            return balance_sheet.Debt(problem="no balance-sheet date")
        def instant(tag):
            return self._instant(facts, [tag], on)

        debt = balance_sheet.interest_bearing_debt(instant, lambda tag: self._dated(facts, tag, on))
        if debt.problem == balance_sheet.NO_DEBT_TAG:
            none, note = balance_sheet.reports_no_debt(instant)
            if none:
                return balance_sheet.Debt(Decimal("0"), Decimal("0"), Decimal("0"), [], [note])
            debt.problem += f"; {note}"
        return debt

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
        notes = []
        for other, value in reported.items():
            if other != tag:
                notes.append(f"tangible_assets leaves out {other} {value}: it may already be inside {tag}")
        return self.with_inventory_and_leases(facts, on, prop, f"{tag} {prop}", notes)

    def with_inventory_and_leases(self, facts: dict, on: str, prop: Decimal, label: str,
                                  notes: list) -> tuple[Optional[Decimal], list[str]]:
        """Tangible assets from a property figure: plus inventory and operating-lease ROU at the same date."""
        total, parts = prop, [label]
        # One inventory figure may hold the other, so the largest counts, as with property.
        built = {t: v for t in REAL_ESTATE_INVENTORY_TAGS if (v := self._instant(facts, [t], on)) is not None}
        homes = max(built, key=built.get, default=None)
        inventory = INVENTORY_TAGS
        if homes and built[homes] > (self._instant(facts, INVENTORY_TAGS, on) or 0):
            inventory = [homes]
        for label, tags in (("inventory", inventory), ("operating-lease ROU", OPERATING_ROU_TAGS)):
            value = self._instant(facts, tags, on)
            if value is None and label == "inventory":
                part = next((t for t in REAL_ESTATE_INVENTORY_TAGS + REAL_ESTATE_INVENTORY_PARTS if self._dated(facts, t, on)), None)
                if part:
                    return None, [f"tangible_assets unknown: {part} is reported without one total of the inventory"]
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

    def _interest_income(self, facts: dict, start: str, end: str, label: str) -> dict:
        """Interest income for one period: reported, reported zero or not reported.

        Not reported stays unknown (owner ruling 2026-12-17). An upper bound is recorded
        beside it for the caller and is never the value, except that when every strict
        upper bound is 0 the interest income is 0.
        """
        def period(tag):
            entry = self._select(facts, [tag], lambda e: e.get("start") == start and e["end"] == end)
            return None if entry is None else Decimal(str(entry["val"]))

        exact = {t: v for t in INTEREST_TAGS if (v := period(t)) is not None}
        bounds = {t: v for t in INTEREST_UPPER_BOUND_TAGS if (v := period(t)) is not None}
        detail = {"status": "not_reported", "value": None, "tag": None, "operating": None,
                  "period": f"{label} {start} to {end}", "upper_bound": None, "notes": []}
        if exact:
            # Two interest-only tags may overlap, so the larger stands alone, never their sum.
            tag, value = max(exact.items(), key=lambda kv: kv[1])
            detail.update(value=value, tag=tag, operating=INTEREST_TAGS[tag],
                          status="reported_zero" if value == 0 else "reported")
            detail["notes"] += [f"{t} {v} also reported, not added: it may overlap {tag}"
                                for t, v in exact.items() if t != tag]
            return detail
        strict = {t: v for t, v in bounds.items() if INTEREST_UPPER_BOUND_TAGS[t]}
        if strict and not any(strict.values()):
            tag = next(iter(strict))
            detail.update(value=Decimal("0"), tag=tag, operating=False, status="reported_zero")
            detail["notes"].append(f"{tag} is 0, and it includes all interest income, so interest income is 0")
            return detail
        if bounds:
            # Two lines can be separate income (VTR: interest on loans, and interest and other
            # income), so only their sum is never below all interest income.
            chosen = strict or bounds
            if len(set(chosen.values())) == 1:
                chosen = dict([next(iter(chosen.items()))])
            detail["upper_bound"] = {"tag": " + ".join(chosen), "value": sum(chosen.values()), "strict": bool(strict)}
        return detail

    def get_financials(self, ticker: str) -> dict:
        facts_payload = self.get_company_facts(ticker)
        if not facts_payload:
            return {}

        facts = facts_payload.get("facts", {}).get("us-gaap", {})
        statement_currency = currency.statement_currency(facts)
        facts = currency.in_one_currency(facts, statement_currency)

        revenue = self._select(
            facts,
            REVENUE_TAGS,
            self._is_annual,
        )
        income_label, income_problem = "FY", None
        if revenue is None:
            revenue, income_problem = self._year_to_date(facts)
            if revenue:
                income_label = f"{months_of(revenue['start'], revenue['end'])} months"
        total_income = Decimal(str(revenue["val"])) if revenue else None
        fy_start = revenue["start"] if revenue else None
        fy_end = revenue["end"] if revenue else None

        # Every balance-sheet figure is read at one date: the latest Assets instant,
        # which may not precede the annual income period. Some filers tag the total only on
        # the other side of the balance sheet, where it is the same figure (SEI Investments).
        assets = self._select(
            facts,
            ["Assets", "LiabilitiesAndStockholdersEquity"],
            lambda e: not e.get("start") and (fy_end is None or e["end"] >= fy_end),
        )
        balance_date = assets["end"] if assets else None
        total_assets = Decimal(str(assets["val"])) if assets else None
        tangible_assets, tangible_notes = self._tangible_assets(facts, balance_date)
        cash = self._instant(facts, ["CashAndCashEquivalentsAtCarryingValue"], balance_date)
        securities, securities_notes, securities_problem = (None, [], "no balance-sheet date")
        if balance_date:
            securities, securities_notes, securities_problem = balance_sheet.interest_bearing_securities(
                lambda tag: self._instant(facts, [tag], balance_date),
                lambda tag: self._dated(facts, tag, balance_date), cash,
            )

        debt = self._interest_bearing_debt(facts, balance_date)

        # A cover-page fact: in the dei taxonomy, dated after the balance sheet.
        shares = self._select(
            facts_payload.get("facts", {}).get("dei", {}),
            ["EntityCommonStockSharesOutstanding"],
            lambda e: not e.get("start") and (balance_date is None or e["end"] >= balance_date),
            unit="shares",
        )
        shares_outstanding = Decimal(str(shares["val"])) if shares else None

        interest = self._interest_income(facts, fy_start, fy_end, income_label) if revenue else None

        periods = []
        if balance_date:
            periods.append(f"balance sheet {balance_date}")
        if revenue:
            periods.append(f"income {income_label} {fy_start} to {fy_end}")
        as_of = "; ".join(periods) or None

        return {
            "statement_currency": statement_currency,
            "total_income": total_income,
            "total_assets": total_assets,
            "tangible_assets": tangible_assets,
            "tangible_assets_notes": tangible_notes,
            # Borrowings alone; the debt_scope ruling says whether the finance leases are added.
            "interest_bearing_debt": debt.borrowings,
            "finance_leases": debt.finance_leases,
            "debt_notes": debt.notes,
            "debt_problem": debt.problem,
            "debt_unproven": debt.unproven,
            "debt_components": debt.components,
            "cash_equivalents": cash,
            "interest_bearing_securities": securities,
            "securities_notes": securities_notes,
            "securities_problem": securities_problem,
            # Every us-gaap amount at that date, for the range of a figure that is unclear.
            "balance_figures": {t: v for t in facts if (v := self._instant(facts, [t], balance_date)) is not None},
            "shares_outstanding": shares_outstanding,
            "interest_income_detail": interest,
            "held": interest_estimate.held(
                facts, fy_start, balance_date, lambda tag, on: self._instant(facts, [tag], on)),
            "as_of": as_of,
            "balance_sheet_date": balance_date,
            "income_period_start": fy_start,
            "income_period_end": fy_end,
            "income_problem": income_problem,
            "cik": facts_payload.get("cik") and str(facts_payload["cik"]).zfill(10),
            "filer_notes": facts_payload.get("filer_notes", []),
        }
