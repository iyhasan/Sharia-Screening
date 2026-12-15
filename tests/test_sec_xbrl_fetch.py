import io
import socket
import urllib.error

import pytest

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
