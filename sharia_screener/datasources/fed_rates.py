"""Daily exchange rates from the Federal Reserve Board's H.10 release (public domain)."""
from __future__ import annotations

import html
import http.client
import re
import urllib.request
from datetime import date, datetime
from decimal import Decimal

from sharia_screener.exceptions import UpstreamDataError

PAGE = "https://www.federalreserve.gov/releases/h10/hist/dat00_{code}.htm"
CODES = {"AUD": "al", "BRL": "bz", "CAD": "ca", "CNY": "ch", "DKK": "dn", "EUR": "eu", "HKD": "hk", "INR": "in",
         "JPY": "ja", "MYR": "ma", "MXN": "mx", "NZD": "nz", "NOK": "no", "SGD": "si", "ZAR": "sf", "KRW": "ko",
         "LKR": "sl", "SEK": "sd", "CHF": "sz", "TWD": "ta", "THB": "th", "GBP": "uk"}
_ROW = re.compile(r"(\d{1,2}-[A-Z]{3}-\d\d)\s+(\d+(?:\.\d+)?)(?=\s|$)")



def _get(url: str) -> str:
    # Not the SEC User-Agent: that one holds the user's contact details, which only the SEC asks for.
    request = urllib.request.Request(url, headers={"User-Agent": "sharia-screener"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8", "replace")
    except (OSError, http.client.HTTPException) as exc:
        raise UpstreamDataError(f"Federal Reserve request failed: {url}") from exc


class FedRates:
    name = "Federal Reserve H.10 release"

    def __init__(self, fetch=_get):
        self._fetch = fetch
        self._read: dict = {}

    def per_usd(self, currency: str) -> dict:
        """{day: units of `currency` for one US dollar}; empty for a currency the release does not carry."""
        code = CODES.get(currency)
        if code is None:
            return {}
        if currency not in self._read:
            self._read[currency] = _parse(self._fetch(PAGE.format(code=code)), currency)
        return self._read[currency]


def _parse(page: str, currency: str) -> dict:
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    # The page says which way round its rates are: the euro's are dollars per euro, the yen's yen per dollar.
    stated = re.search(r"\(Rates in ([^)]*)\)", text)
    direction = stated.group(1).lower() if stated else ""
    inverted = direction.startswith("u.s. dollars per")
    if not inverted and not direction.endswith("per u.s. dollar"):
        raise UpstreamDataError(f"Federal Reserve {currency} page does not say which way its rates are quoted")
    rates = {}
    for day, rate in _ROW.findall(text):
        value = Decimal(rate)
        if value:
            rates[datetime.strptime(day.title(), "%d-%b-%y").date()] = 1 / value if inverted else value
    return rates
