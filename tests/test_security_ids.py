import pytest

from fund_reports import FakeSec, holding, report
from sharia_screener.datasources.security_ids import SecurityIds
from sharia_screener.market_cap_history import Unknown

AAPL = ("20261201", "037833100", "AAPL")


@pytest.fixture(autouse=True)
def own_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("SHARIA_SCREENER_CACHE", str(tmp_path))


def _ids(rows, tickers, reference=()):
    return SecurityIds(FakeSec({"VTI": "S9"}, {"S9": [("NPORT-P", "2026-11-27", "9")]},
                               {"9": report(*reference, series="S9")}, tickers, rows))


def test_a_cusip_gives_the_ticker():
    found = _ids([AAPL], {"AAPL": "0000320193"}).find("037833100", "")
    assert (found.ticker, found.cik) == ("AAPL", "0000320193")


def test_a_us_isin_holds_the_cusip():
    assert _ids([AAPL], {"AAPL": "0000320193"}).find("", "US0378331005").ticker == "AAPL"


def test_the_files_drop_the_mark_of_a_share_class():
    rows = [("20261201", "084670702", "BRKB")]
    assert _ids(rows, {"BRK-B": "1", "BRK-A": "1"}).find("084670702", "").ticker == "BRK-B"
    with pytest.raises(Unknown, match="may stand for"):
        _ids(rows, {"BRK-B": "1", "BRKB": "2"}).find("084670702", "")


def test_a_foreign_isin_is_matched_through_another_funds_report():
    rows, tickers = [("20261201", "G54950103", "LIN")], {"LIN": "0001707925"}
    linde = holding("Linde PLC", "1", cusip="G54950103", isin="IE000S9YS762")

    found = _ids(rows, tickers, [linde]).find("", "IE000S9YS762")
    assert found.ticker == "LIN" and "another fund's Form N-PORT" in found.source
    with pytest.raises(Unknown, match="no official source"):
        _ids(rows, tickers).find("", "IE000S9YS762")


def test_a_symbol_passed_to_another_issuer_is_not_followed():
    rows = [("20261115", "868459108", "SUPN"), ("20261201", "45579U109", "SUPN")]
    with pytest.raises(Unknown, match="another CUSIP issuer"):
        _ids(rows, {"SUPN": "1"}).find("868459108", "")


def test_a_renamed_company_keeps_its_latest_symbol():
    rows = [("20261115", "278768106", "SATS"), ("20261201", "278768106", "ECHO")]
    assert _ids(rows, {"ECHO": "1", "SATS": "2"}).find("278768106", "").ticker == "ECHO"


def test_what_the_sec_does_not_list_is_unknown():
    with pytest.raises(Unknown, match="current ticker list"):
        _ids([("20261201", "49177J102", "KVUE")], {}).find("49177J102", "")
    with pytest.raises(Unknown, match="fails-to-deliver files"):
        _ids([AAPL], {}).find("084670108", "")
    with pytest.raises(Unknown, match="no CUSIP"):
        _ids([AAPL], {}).find("", "")
