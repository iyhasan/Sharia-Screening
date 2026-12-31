"""The labels a filer shows for a tag, from the label linkbase filed with its XBRL."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from sharia_screener.datasources.sec_filing_source import Filing
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource
from sharia_screener.exceptions import UpstreamDataError

_LINK = "{http://www.xbrl.org/2003/linkbase}"
_XLINK = "{http://www.w3.org/1999/xlink}"


def parse_shown_labels(xml_text: str, concept: str) -> set:
    """Every label shown for a concept ("us-gaap:InterestAndOtherIncome"), lower case.

    The standard-role label is the taxonomy's own name for the tag; it counts only when the
    filer gives no other, and the documentation text never does.
    """
    root = ET.fromstring(xml_text)
    element = concept.replace(":", "_")
    locators = {loc.get(_XLINK + "label") for loc in root.iter(_LINK + "loc")
                if loc.get(_XLINK + "href", "").split("#")[-1] == element}
    targets = {arc.get(_XLINK + "to") for arc in root.iter(_LINK + "labelArc") if arc.get(_XLINK + "from") in locators}
    by_role = {}
    for label in root.iter(_LINK + "label"):
        role = label.get(_XLINK + "role", "").split("/")[-1]
        if label.get(_XLINK + "label") in targets and role != "documentation":
            by_role.setdefault(role, set()).add(" ".join((label.text or "").split()).lower())
    shown = set().union(*(texts for role, texts in by_role.items() if role != "label"))
    return shown or by_role.get("label", set())


def shown_labels(sec: SecXbrlSource, filing: Filing, concept: str) -> set:
    """Labels shown for a concept in a filing; empty when it has no label linkbase of its own."""
    base = filing.instance_url.rsplit("/", 1)[0] + "/"
    names = [item.get("name", "") for item in sec._fetch_json(base + "index.json")["directory"]["item"]]
    # Some filers embed the linkbase in their schema file.
    files = [n for n in names if n.endswith("_lab.xml")] or [n for n in names if n.endswith(".xsd")]
    if len(files) != 1:
        return set()
    try:
        return parse_shown_labels(sec._fetch_text(base + files[0]), concept)
    except ET.ParseError as exc:
        raise UpstreamDataError(f"SEC label linkbase could not be parsed: {base + files[0]}") from exc
