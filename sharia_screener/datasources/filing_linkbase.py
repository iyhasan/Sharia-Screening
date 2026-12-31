"""A filing's own structure: which balance-sheet lines add up to which total, and what it calls a line.

companyfacts gives figures without saying which of them are lines of the balance sheet
and which are note figures already inside one. The calculation linkbase says so: the
children of one total are separate lines, including those under the filer's own tags.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from typing import Optional

from sharia_screener.datasources.sec_filing_source import PERIOD_FORMS, SecFilingSource
from sharia_screener.datasources.sec_xbrl_source import FOREIGN_ANNUAL_FORMS, SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

_XLINK = "{http://www.w3.org/1999/xlink}"
_LINK = "{http://www.xbrl.org/2003/linkbase}"
NET_INCOME = {"NetIncomeLoss", "ProfitLoss", "NetIncomeLossAvailableToCommonStockholdersBasic"}
LIABILITIES_AND_EQUITY = "LiabilitiesAndStockholdersEquity"


def _concept(href: str) -> str:
    # "...us-gaap-2026.xsd#us-gaap_Assets" -> "Assets"; a filer's own "tsla_X" keeps its prefix.
    name = href.split("#")[-1]
    return name[len("us-gaap_"):] if name.startswith("us-gaap_") else name


def _parse(xml_text: str) -> ET.Element:
    try:
        return ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise UpstreamDataError("SEC XBRL linkbase could not be parsed") from exc


def _calculations(xml_text: str) -> list:
    """Each statement or note table in a calculation linkbase as {total: [(line, weight), ...]}."""
    trees = []
    for link in _parse(xml_text).iter(_LINK + "calculationLink"):
        names = {loc.get(_XLINK + "label"): _concept(loc.get(_XLINK + "href")) for loc in link.iter(_LINK + "loc")}
        tree = {}
        for arc in link.iter(_LINK + "calculationArc"):
            total, line = names.get(arc.get(_XLINK + "from")), names.get(arc.get(_XLINK + "to"))
            try:
                weight = Decimal(arc.get("weight") or "").normalize()
            except InvalidOperation:
                raise UpstreamDataError("SEC XBRL calculation linkbase has a line without a weight") from None
            if total is None or line is None:
                raise UpstreamDataError("SEC XBRL calculation linkbase names a line it does not define")
            tree.setdefault(total, []).append((line, weight))
        trees.append(tree)
    return trees


def balance_sheets(xml_text: str) -> list:
    return [tree for tree in _calculations(xml_text) if "Assets" in tree and LIABILITIES_AND_EQUITY in tree]


def income_statement_lines(xml_text: str, tags: list) -> list:
    """The lines that are no total in each calculation of net income that has every one of `tags`."""
    found = []
    for tree in _calculations(xml_text):
        lines = {line for children in tree.values() for line, _ in children}
        if NET_INCOME & (set(tree) | lines) and set(tags) <= lines:
            found.append(sorted(lines - set(tree)))
    return found


def captions(xml_text: str, tag: str) -> list:
    """Every label the filer gives a us-gaap tag, its documentation text left out."""
    found = []
    for link in _parse(xml_text).iter(_LINK + "labelLink"):
        locs = {loc.get(_XLINK + "label") for loc in link.iter(_LINK + "loc")
                if _concept(loc.get(_XLINK + "href")) == tag}
        labels = {arc.get(_XLINK + "to") for arc in link.iter(_LINK + "labelArc") if arc.get(_XLINK + "from") in locs}
        found += [(label.text or "").strip() for label in link.iter(_LINK + "label")
                  if label.get(_XLINK + "label") in labels
                  and not (label.get(_XLINK + "role") or "").endswith("documentation")]
    return found


class FilingLinkbases:
    def __init__(self, sec: SecXbrlSource):
        self.sec = sec

    def _read(self, cik: str, accession: str, suffix: str) -> Optional[str]:
        base = SecFilingSource.ARCHIVE_URL.format(cik=int(cik), accession=accession.replace("-", ""))
        items = self.sec._fetch_json(base + "index.json").get("directory", {}).get("item", [])
        names = [item.get("name", "") for item in items]
        # Some filers put every linkbase inside the schema file instead.
        for ending in (suffix, ".xsd"):
            found = [n for n in names if n.endswith(ending)]
            if found:
                return self.sec._fetch_text(base + found[0]) if len(found) == 1 else None
        return None

    def balance_sheets(self, ticker: str, day: str) -> list:
        """The balance sheets of the original 10-K or 10-Q for `day`; none when it has no structure to read."""
        cik = self.sec._get_cik(ticker)
        if not cik:
            return []
        recent = (
            self.sec._fetch_json(SecXbrlSource.SUBMISSIONS_URL.format(cik=cik)).get("filings", {}).get("recent", {})
        )
        rows = zip(recent.get("form", []), recent.get("accessionNumber", []), recent.get("reportDate", []))
        for form, accession, period in rows:
            if (form in PERIOD_FORMS or form in FOREIGN_ANNUAL_FORMS) and period == day:
                text = self._read(cik, accession, "_cal.xml")
                return balance_sheets(text) if text else []
        return []

    def income_statement_lines(self, filing, tags: list) -> list:
        text = self._read(filing.cik, filing.accession, "_cal.xml")
        return income_statement_lines(text, tags) if text else []

    def captions(self, filing, tag: str) -> list:
        text = self._read(filing.cik, filing.accession, "_lab.xml")
        return captions(text, tag) if text else []
