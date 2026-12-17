import pytest

from sharia_screener import LocalJsonProvider, ScreenEngine
from sharia_screener.datasources import yfinance_source
from sharia_screener.datasources.yfinance_source import YFinanceSource
from tests.test_industry_table import FINANCIALS
from tests.test_unified_profile import provider  # noqa: F401  (fixture)


def local(profile, financials=FINANCIALS):
    company = {"profile": {"name": "Acme Holdings", "sector": "", "industry": "", **profile}}
    if financials is not None:
        company["financials"] = financials
    return LocalJsonProvider({"companies": {"TEST": company}})


def screen(profile, financials=FINANCIALS):
    return ScreenEngine(local(profile, financials)).screen("TEST", fail_on_insufficient_data=False)


def test_result_names_the_source_of_each_industry_match(provider):
    yahoo = {"LVS": {"name": "Las Vegas Sands", "sector": "Consumer Cyclical",
                     "industry": "Resorts & Casinos", "industry_field": "industry"}}
    result = ScreenEngine(provider(yahoo)).screen("LVS")
    assert result.reason_codes == ["prohibited_activity"]
    hit = [m for m in result.industry_matches if m["classification"] == "prohibited"][0]
    assert hit["from"] == "Yahoo Finance (industry)"
    assert "from Yahoo Finance (industry)" in result.report


@pytest.mark.parametrize(
    "info, field",
    [
        ({"industry": "Resorts & Casinos"}, "industry"),
        ({"industryDisp": "Resorts & Casinos"}, "industryDisp"),
        ({"industryKey": "resorts-casinos"}, "industryKey"),
    ],
)
def test_yahoo_profile_falls_back_to_display_name_and_key(monkeypatch, info, field):
    monkeypatch.setattr(yfinance_source, "_fetch", lambda ticker, what, getter: info)
    profile = YFinanceSource().get_profile("LVS")
    assert profile["industry_field"] == field
    assert screen({"industry": profile["industry"]}).reason_codes == ["prohibited_activity"]
