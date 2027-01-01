"""The highest US dollar market rate of each month, from the Federal Reserve Board's H.15 release (public domain).

data/fed_monthly_rates.json ships with the package. A month it does not hold is read from the
Board's own file, once per process. `python -m sharia_screener.datasources.interest_rates` rewrites it.
"""
from __future__ import annotations

import http.client
import io
import json
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sharia_screener.exceptions import UpstreamDataError

URL = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip"
FILE = Path(__file__).parent.parent / "data" / "fed_monthly_rates.json"
FIRST_MONTH = "2018-01"
# Treasury yields and bills, federal funds, and commercial paper: what cash can be placed in. The
# prime and discount rates are charged to borrowers, and inflation-indexed yields leave inflation out.
_PLACED = ("RIFLGFC", "RIFSGFS", "RIFSPFF", "RIFSPP")
_INDEXED = "_XII_"


def _download() -> bytes:
    # Not the SEC User-Agent: that one holds the user's contact details, which only the SEC asks for.
    request = urllib.request.Request(URL, headers={"User-Agent": "sharia-screener"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except (OSError, http.client.HTTPException) as exc:
        raise UpstreamDataError(f"Federal Reserve request failed: {URL}") from exc


def parse(archive: bytes) -> dict:
    """{month: highest rate in percent, as text} from the release's zip file."""
    highest, counted = {}, False
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as files, files.open("H15_data.xml") as data:
            for event, node in ET.iterparse(data, events=("start", "end")):
                name = node.tag.rpartition("}")[2]
                if name == "Series" and event == "start":
                    series = node.get("SERIES_NAME", "")
                    counted = series.endswith(".M") and series.startswith(_PLACED) and _INDEXED not in series
                elif name == "Obs" and event == "end":
                    month = node.get("TIME_PERIOD", "")[:7]
                    if counted and month >= FIRST_MONTH and node.get("OBS_STATUS") == "A":
                        highest[month] = max(highest.get(month, "0"), node.get("OBS_VALUE"), key=Decimal)
                if event == "end":
                    node.clear()
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        raise UpstreamDataError("The Federal Reserve H.15 file could not be read") from exc
    if not highest:
        raise UpstreamDataError("The Federal Reserve H.15 file holds no monthly rates")
    return dict(sorted(highest.items()))


@lru_cache(maxsize=1)
def _shipped() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))["highest_rate"]


@lru_cache(maxsize=1)
def _live() -> dict:
    return parse(_download())


def highest(months: list) -> dict:
    """{month: the highest rate, as a fraction}. A month the release does not hold is an error, never a guess."""
    rates = _shipped()
    if any(m not in rates for m in months):
        rates = {**rates, **_live()}
    missing = [m for m in months if m not in rates]
    if missing:
        raise UpstreamDataError(f"the Federal Reserve H.15 release has no rates for {', '.join(missing)}")
    return {m: Decimal(rates[m]) / 100 for m in months}


if __name__ == "__main__":
    FILE.write_text(json.dumps({
        "about": "The highest monthly rate, in percent, among the Treasury yields, federal funds and commercial paper "
                 "of the Federal Reserve Board's H.15 release. Written by sharia_screener/datasources/interest_rates.py.",
        "source": URL, "highest_rate": parse(_download())}, indent=1) + "\n", encoding="utf-8")
