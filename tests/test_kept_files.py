"""What is read from disk instead of the SEC, and above all what is not."""
import json
import os
from datetime import datetime, timedelta

import pytest

from sharia_screener.datasources import sec_xbrl_source
from sharia_screener.datasources.kept_files import HOUR, KeptFiles
from sharia_screener.datasources.sec_xbrl_source import SecXbrlSource

CIK = "0000000001"
FOLDER = "https://www.sec.gov/Archives/edgar/data/1/000000000126000001/"
LIST, FACTS = SecXbrlSource.SUBMISSIONS_URL.format(cik=CIK), SecXbrlSource.FACTS_URL.format(cik=CIK)


@pytest.fixture
def sec(monkeypatch):
    """New sources share the disk, as later screenings do; `asked` is what reached the SEC."""
    served, asked = {}, []
    monkeypatch.setattr(SecXbrlSource, "_download", lambda self, url: asked.append(url) or served[url])

    def source():
        asked.clear()
        return SecXbrlSource(user_agent="test")
    source.served, source.asked = served, asked
    return source


def filings(*rows):
    return json.dumps({"filings": {"recent": {"accessionNumber": [a for a, _ in rows], "isXBRL": [x for _, x in rows]}}}).encode()


def folder(age_days):
    changed = (datetime.now() - timedelta(days=age_days)).strftime("%Y-%m-%d %H:%M:%S")
    return json.dumps({"directory": {"item": [{"name": "a.xml", "last-modified": changed}]}}).encode()


def test_a_filed_document_is_downloaded_once(sec):
    sec.served[FOLDER + "a_htm.xml"] = b"<xbrl>1.10</xbrl>"
    assert sec()._fetch_text(FOLDER + "a_htm.xml") == sec()._fetch_text(FOLDER + "a_htm.xml") == "<xbrl>1.10</xbrl>"
    assert sec.asked == []


@pytest.mark.parametrize("name, body", [("a.xml", b"<!DOCTYPE html><p>Request rate exceeded</p>"), ("a.xml", b" "), ("index.json", b"{}")])
def test_an_error_page_is_never_kept(sec, name, body):
    sec.served[FOLDER + name] = body
    sec()._fetch_bytes(FOLDER + name)
    sec()._fetch_bytes(FOLDER + name)
    assert sec.asked == [FOLDER + name]


def test_a_new_filing_s_folder_is_read_again_until_it_settles(sec):
    sec.served[FOLDER + "index.json"] = folder(age_days=1)
    sec()._fetch_bytes(FOLDER + "index.json")
    sec.served[FOLDER + "index.json"] = folder(age_days=10)
    assert sec()._fetch_bytes(FOLDER + "index.json") == folder(age_days=10)
    sec()._fetch_bytes(FOLDER + "index.json")
    assert sec.asked == []


def test_a_damaged_copy_is_downloaded_again(sec):
    sec.served[FOLDER + "a.xml"] = b"<a/>"
    source = sec()
    source._fetch_bytes(FOLDER + "a.xml")
    kept = next(source.kept.directory.rglob("a.xml.gz"))
    kept.write_bytes(kept.read_bytes()[:-9])
    assert source._fetch_bytes(FOLDER + "a.xml") == b"<a/>" and len(sec.asked) == 2


def test_figures_are_read_again_as_soon_as_the_company_files_new_ones(sec):
    sec.served.update({LIST: filings(("10-K", 1)), FACTS: b'{"facts": {"v": 1.10}}'})
    assert sec()._facts_of(CIK) == sec()._facts_of(CIK) == {"facts": {"v": 1.1}}
    assert sec.asked == [LIST]
    # An insider's trade has no figures; an amended report does.
    sec.served.update({LIST: filings(("form-4", 0), ("10-K", 1)), FACTS: b'{"facts": {"v": 2}}'})
    assert sec()._facts_of(CIK) == {"facts": {"v": 1.1}}
    sec.served[LIST] = filings(("10-K-A", 1), ("form-4", 0), ("10-K", 1))
    source = sec()
    assert source._facts_of(CIK) == {"facts": {"v": 2}}
    assert len(list(source.kept.directory.rglob(f"{CIK}-*"))) == 1


def test_figures_are_read_again_daily(sec):
    sec.served.update({LIST: filings(("10-K", 1)), FACTS: b'{"facts": 1}'})
    source = sec()
    source._facts_of(CIK)
    kept = next(source.kept.directory.rglob(f"{CIK}-*"))
    os.utime(kept, (kept.stat().st_mtime - 25 * HOUR,) * 2)
    sec()._facts_of(CIK)
    assert sec.asked == [LIST, FACTS]


def test_without_a_list_of_filings_nothing_says_the_figures_are_current(sec):
    sec.served.update({LIST: b"{}", FACTS: b'{"facts": 1}'})
    sec()._facts_of(CIK)
    sec()._facts_of(CIK)
    assert sec.asked == [LIST, FACTS]


def test_the_list_of_filings_is_asked_again_by_every_screening_and_after_a_minute(sec, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(sec_xbrl_source.time, "monotonic", lambda: now[0])
    sec.served[LIST] = filings()
    source = sec()
    source._fetch_bytes(LIST), source._fetch_bytes(LIST)
    assert sec.asked == [LIST]
    now[0] += SecXbrlSource.LIST_SECONDS + 1
    source._fetch_bytes(LIST)
    assert sec.asked == [LIST, LIST]
    sec()._fetch_bytes(LIST)
    assert sec.asked == [LIST]


def test_a_disk_that_cannot_be_written_stops_no_screening(sec, monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("SHARIA_SCREENER_CACHE", str(tmp_path / "file"))
    sec.served[FOLDER + "a.xml"] = b"<a/>"
    assert sec()._fetch_bytes(FOLDER + "a.xml") == b"<a/>"
    assert KeptFiles().read("filings/1/x/a.xml") is None


def test_an_application_can_keep_the_files_itself(monkeypatch):
    from sharia_screener.providers.unified_provider import UnifiedProvider

    class Mine:
        held = {}

        def read(self, name, max_age=None):
            return self.held.get(name)

        def keep(self, name, body):
            self.held[name] = body

    provider = UnifiedProvider(sec_user_agent="test", kept_files=Mine())
    monkeypatch.setattr(SecXbrlSource, "_download", lambda self, url: b"<a/>")
    provider.sec._fetch_bytes(FOLDER + "a.xml")
    assert Mine.held == {"filings/1/000000000126000001/a.xml": b"<a/>"}
    assert provider.prices.kept is provider.sec.kept
