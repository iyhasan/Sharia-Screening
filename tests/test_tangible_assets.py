"""Tangible assets are real assets only (owner ruling 2026-12-17, docs/ESTIMATES.md section 3)."""
import json
from decimal import Decimal
from pathlib import Path

import pandas as pd

from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.datasources.yfinance_source import YFinanceSource

FIXTURES = Path(__file__).parent / "fixtures"
ON = "2026-06-30"


def instant(val, end=ON):
    return {"end": end, "val": val, "form": "10-K", "fp": "FY", "filed": "2026-08-01"}


def tangible(**tags):
    gaap = {"Assets": {"units": {"USD": [instant(10000)]}}}
    gaap.update({t: {"units": {"USD": v if isinstance(v, list) else [instant(v)]}} for t, v in tags.items()})
    source = SecXbrlSource(user_agent="sharia-screener tests")
    source.get_company_facts = lambda ticker: {"facts": {"us-gaap": gaap}}
    fin = source.get_financials("TEST")
    return fin["tangible_assets"], fin["tangible_assets_notes"]


def test_cash_receivables_and_net_tangible_assets_never_count():
    value, notes = tangible(
        PropertyPlantAndEquipmentNet=1000, InventoryNet=200, OperatingLeaseRightOfUseAsset=50,
        NetTangibleAssets=9000, AccountsReceivableNetCurrent=3000, CashAndCashEquivalentsAtCarryingValue=4000,
    )
    assert value == Decimal("1250")
    assert notes == ["tangible_assets = real assets only: PropertyPlantAndEquipmentNet 1000 + inventory 200 "
                     "+ operating-lease ROU 50"]


def test_overlapping_property_tags_count_the_largest_once():
    # PP&E may already include finance-lease ROU: adding both could overstate and pass a failing company.
    value, notes = tangible(PropertyPlantAndEquipmentNet=1000, FinanceLeaseRightOfUseAsset=300, InventoryNet=10,
                            OperatingLeaseRightOfUseAsset=5)
    assert value == Decimal("1015")
    assert "tangible_assets leaves out FinanceLeaseRightOfUseAsset 300: it may already be inside " \
           "PropertyPlantAndEquipmentNet" in notes


def test_combined_ppe_and_finance_lease_tag_wins():
    value, _ = tangible(
        PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization=1300,
        PropertyPlantAndEquipmentNet=1000, FinanceLeaseRightOfUseAsset=300,
    )
    assert value == Decimal("1300")


def test_no_property_tag_is_unknown_not_zero():
    value, notes = tangible(InventoryNet=200, OperatingLeaseRightOfUseAsset=50)
    assert value is None
    assert notes == ["tangible_assets unknown: no PP&E or other property tag at the balance-sheet date"]


def test_stale_property_tag_is_unknown():
    value, _ = tangible(PropertyPlantAndEquipmentNet=[instant(1000, end="2025-06-30")], InventoryNet=200)
    assert value is None


def test_unreported_inventory_and_leases_count_as_none_with_a_note():
    value, notes = tangible(PropertyPlantAndEquipmentNet=1000)
    assert value == Decimal("1000")
    assert "tangible_assets: no inventory reported, counted as none" in notes
    assert "tangible_assets: no operating-lease ROU reported, counted as none" in notes


def test_conflicting_inventory_figures_are_unknown_not_none():
    value, notes = tangible(PropertyPlantAndEquipmentNet=1000, InventoryNet=[instant(200), instant(250)])
    assert value is None
    assert notes == ["tangible_assets unknown: conflicting inventory figures at the balance-sheet date"]


def test_inventory_net_of_customer_advances_is_read():
    value, _ = tangible(PropertyPlantAndEquipmentNet=1000,
                        InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings=70)
    assert value == Decimal("1070")


def test_a_homebuilders_land_and_houses_are_inventory():
    # DHI at 2026-09-30, in millions; the parts are inside the total.
    value, notes = tangible(PropertyPlantAndEquipmentNet=634, InventoryRealEstate=25066,
                            InventoryHomesUnderConstruction=7520, InventoryRealEstateLandAndLandDevelopmentCosts=14692)
    assert value == Decimal("25700")
    assert "tangible_assets: no inventory reported, counted as none" not in notes
    # PHM and TOL use another total.
    assert tangible(PropertyPlantAndEquipmentNet=297, InventoryOperativeBuilders=10784)[0] == Decimal("11081")


def test_two_inventory_totals_count_the_largest_once():
    assert tangible(PropertyPlantAndEquipmentNet=100, InventoryNet=30, InventoryRealEstate=500)[0] == Decimal("600")
    assert tangible(PropertyPlantAndEquipmentNet=100, InventoryNet=800, InventoryRealEstate=500)[0] == Decimal("900")


def test_parts_of_an_inventory_without_a_total_are_unknown_not_none():
    value, notes = tangible(PropertyPlantAndEquipmentNet=100, InventoryRealEstateLandAndLandDevelopmentCosts=22)
    assert value is None
    assert notes == ["tangible_assets unknown: InventoryRealEstateLandAndLandDevelopmentCosts is reported without "
                     "one total of the inventory"]


def test_googl_fixture_uses_the_combined_tag():
    source = SecXbrlSource(user_agent="sharia-screener tests")
    source.get_company_facts = lambda t: json.loads((FIXTURES / "sec_companyfacts_googl.json").read_text())
    fin = source.get_financials("GOOGL")
    assert fin["tangible_assets_notes"][0].startswith(
        "tangible_assets = real assets only: "
        "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization ")


class FakeTicker:
    def __init__(self, rows):
        self.balance_sheet = pd.DataFrame({pd.Timestamp(ON): rows}).astype(float)
        self.financials = pd.DataFrame()


def yahoo(monkeypatch, rows):
    monkeypatch.setattr(yfinance_source.yf, "Ticker", lambda symbol: FakeTicker(rows))
    fin = YFinanceSource().get_financials("abc")
    return fin["tangible_assets"], fin["tangible_assets_notes"]


def test_yahoo_uses_net_ppe_and_inventory_never_net_tangible_assets(monkeypatch):
    value, _ = yahoo(monkeypatch, {"Net PPE": 100.0, "Inventory": 20.0, "Net Tangible Assets": 900.0,
                                   "Receivables": 500.0})
    assert value == Decimal("120.0")


def test_yahoo_without_net_ppe_is_unknown(monkeypatch):
    value, notes = yahoo(monkeypatch, {"Inventory": 20.0, "Net Tangible Assets": 900.0})
    assert value is None
    assert notes == ["tangible_assets unknown: Yahoo Finance has no Net PPE"]


def test_yahoo_without_inventory_counts_none_with_a_note(monkeypatch):
    value, notes = yahoo(monkeypatch, {"Net PPE": 100.0})
    assert value == Decimal("100.0")
    assert "tangible_assets: no inventory reported, counted as none" in notes
