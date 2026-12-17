import http.client
import io
import socket
import ssl
import urllib.error

import pytest

from sharia_screener import ScreenEngine
from sharia_screener.datasources import sec_xbrl_source
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK0000000001.json"


@pytest.mark.parametrize("error", [
    socket.timeout("timed out"),
    TimeoutError("timed out"),
    urllib.error.HTTPError(URL, 429, "Too Many Requests", {}, io.BytesIO()),
])
@pytest.mark.parametrize("method", ["_fetch_json", "_fetch_text"])
def test_fetch_errors_become_upstream_errors(monkeypatch, error, method):
    timeouts = []

    def fake_urlopen(req, timeout=None):
        timeouts.append(timeout)
        raise error

    monkeypatch.setattr(sec_xbrl_source.urllib.request, "urlopen", fake_urlopen)
    source = SecXbrlSource(user_agent="test test@example.com")
    with pytest.raises(UpstreamDataError, match="SEC request failed"):
        getattr(source, method)(URL)
    assert timeouts == [30]


class _Response:
    def __init__(self, read):
        self.read = read

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _raise(error):
    def read():
        raise error
    return read


READ_ERRORS = [
    ConnectionResetError(54, "Connection reset by peer"),
    http.client.IncompleteRead(b"{", 100),
    ssl.SSLError("bad record mac"),
]


@pytest.mark.parametrize("error", READ_ERRORS)
@pytest.mark.parametrize("method", ["_fetch_json", "_fetch_text"])
def test_errors_while_reading_the_body_become_upstream_errors(monkeypatch, error, method):
    monkeypatch.setattr(
        sec_xbrl_source.urllib.request, "urlopen", lambda req, timeout=None: _Response(_raise(error))
    )
    with pytest.raises(UpstreamDataError, match="SEC request failed"):
        getattr(SecXbrlSource(user_agent="test test@example.com"), method)(URL)


@pytest.mark.parametrize("method", ["_fetch_json", "_fetch_text"])
def test_a_server_that_closes_without_answering_is_an_upstream_error(monkeypatch, method):
    def closed(req, timeout=None):
        raise http.client.RemoteDisconnected("Remote end closed connection without response")

    monkeypatch.setattr(sec_xbrl_source.urllib.request, "urlopen", closed)
    with pytest.raises(UpstreamDataError, match="SEC request failed"):
        getattr(SecXbrlSource(user_agent="test test@example.com"), method)(URL)


@pytest.mark.parametrize("method", ["_fetch_json", "_fetch_text"])
def test_a_body_that_is_not_utf8_is_an_upstream_error(monkeypatch, method):
    monkeypatch.setattr(
        sec_xbrl_source.urllib.request, "urlopen", lambda req, timeout=None: _Response(lambda: b"\xff\xfe{}")
    )
    with pytest.raises(UpstreamDataError, match="not UTF-8"):
        getattr(SecXbrlSource(user_agent="test test@example.com"), method)(URL)


@pytest.mark.parametrize("error", READ_ERRORS + [http.client.RemoteDisconnected("closed")])
def test_a_network_failure_ends_the_screen_as_insufficient_data(monkeypatch, error):
    from sharia_screener import UnifiedProvider

    def failing(req, timeout=None):
        raise error

    monkeypatch.setattr(sec_xbrl_source.urllib.request, "urlopen", failing)
    result = ScreenEngine(UnifiedProvider(sec_user_agent="test test@example.com")).screen(
        "AAPL", fail_on_insufficient_data=False
    )
    assert result.status == "insufficient_data"
    assert result.reason_codes == ["data_source_error"]
    assert "SEC request failed" in result.report
