"""Record the trimmed filings behind sharia_screener/data/filed_figures.json into tests/fixtures/.

Needs network and SEC_USER_AGENT in the environment. Keeps the facts each entry reads, whatever
their dimensions and period, plus the traps in EXTRA; labels keep only LABELLED.
"""
from __future__ import annotations

import io
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from sharia_screener.datasources import filed_figures
from sharia_screener.datasources.sec_filing_source import SecFilingSource
from sharia_screener.datasources.sec_xbrl_source import INVENTORY_TAGS, OPERATING_ROU_TAGS, SecXbrlSource

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
INSTANCES = [("GE", "2026-09-30"), ("GEV", "2026-09-30"), ("AEP", "2026-03-31"), ("URI", "2026-09-30"),
             ("VTR", "2026-09-30"), ("CVX", "2026-09-30"), ("CVX", "2025-12-31"), ("TGT", "2026-10-31"),
             ("CMI", "2025-12-31"), ("MPWR", "2025-12-31"), ("IDXX", "2025-12-31"), ("COST", "2026-08-30")]
LABELS = [("IDXX", "2025-12-31"), ("FAST", "2025-12-31"), ("COST", "2026-08-30")]
LABELLED = "us-gaap_InterestAndOtherIncome"
EXTRA = {"us-gaap:" + t for t in INVENTORY_TAGS + OPERATING_ROU_TAGS} | {"us-gaap:Assets", "us-gaap:InterestAndOtherIncome",
                                                    "us-gaap:TimeDepositsAtCarryingValue"}


def _concepts(spec) -> set:
    if isinstance(spec, dict):
        found = {spec["concept"]} if "concept" in spec else set()
        return found.union(*(_concepts(v) for v in spec.values()))
    return set().union(*map(_concepts, spec)) if isinstance(spec, list) else set()


def _register(xml: str) -> dict:
    prefixes = {}
    for _, (prefix, uri) in ET.iterparse(io.StringIO(xml), events=("start-ns",)):
        prefixes.setdefault(uri, prefix)
    for uri, prefix in prefixes.items():
        ET.register_namespace(prefix, uri)
    return prefixes


def trim_instance(xml: str, keep: set) -> str:
    prefixes, root = _register(xml), ET.fromstring(xml)

    def concept(elem):
        uri, _, local = elem.tag[1:].partition("}")
        return f"{prefixes.get(uri)}:{local}"

    facts = [e for e in root if e.get("unitRef") and concept(e) in keep]
    ids = {e.get("contextRef") for e in facts} | {e.get("unitRef") for e in facts}
    for elem in list(root):
        if elem not in facts and elem.get("id") not in ids:
            root.remove(elem)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def trim_labels(xml: str) -> str:
    _register(xml)
    root = ET.fromstring(xml)
    for link in root:
        for elem in list(link):
            if LABELLED not in " ".join(elem.attrib.values()):
                link.remove(elem)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


def main() -> None:
    sec = SecXbrlSource()
    filings = SecFilingSource(sec)
    for ticker, period in INSTANCES:
        filing, _ = filings.filing_for_period(ticker, period)
        entries = filed_figures._issuers().get(filing.cik, {})
        text = trim_instance(sec._fetch_text(filing.instance_url), _concepts(entries) | EXTRA)
        (FIXTURES / f"gap_{ticker.lower()}_{period}.xml").write_text(text)
        time.sleep(1)
    for ticker, period in LABELS:
        filing, _ = filings.filing_for_period(ticker, period)
        base = filing.instance_url.rsplit("/", 1)[0] + "/"
        names = [i["name"] for i in sec._fetch_json(base + "index.json")["directory"]["item"]]
        name = next(n for n in names if n.endswith("_lab.xml"))
        (FIXTURES / f"gap_labels_{ticker.lower()}.xml").write_text(trim_labels(sec._fetch_text(base + name)))
        time.sleep(1)


if __name__ == "__main__":
    main()
