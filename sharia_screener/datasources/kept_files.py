"""SEC files kept on disk after the first read, so a later screening does not download them again.

A filed document never changes: an amendment is a new filing. Lists that do change are kept for
an hour at most. Nothing here decides which report is the newest; that is always asked of the SEC.
"""
from __future__ import annotations

import contextlib
import gzip
import json
import os
import re
import time
import uuid
import zlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

HOUR = 3600
_FILED = re.compile(r"https://www\.sec\.gov/Archives/edgar/data/(\d+)/(\d{18})/([\w.-]+)")
_LISTS = re.compile(r"https://www\.sec\.gov/(files/company_tickers\.json|data-research/[\w/-]+)")
# The SEC still adds files to a filing's folder in the days after it is accepted.
_SETTLED = timedelta(days=3)


def cache_directory() -> Path:
    given = os.getenv("SHARIA_SCREENER_CACHE")
    return Path(given) if given else Path.home() / ".cache" / "sharia-screener"


def place(url: str) -> tuple:
    """(name it is kept under, seconds it may be reused or None for good); no name when it is never kept."""
    filed = _FILED.fullmatch(url)
    if filed:
        return "filings/" + "/".join(filed.groups()), None
    listed = _LISTS.fullmatch(url)
    return ("lists/" + listed[1].replace("/", "_"), HOUR) if listed else (None, None)


def complete(name: str, body: bytes) -> bool:
    """Whether this is the file itself in its last form, not an error page or a folder still being filled."""
    if not body.strip():
        return False
    if name.endswith((".json", ".xml", ".xsd")) and re.match(rb"\s*<(!doctype )?html", body, re.I):
        return False
    if name.startswith("filings/") and name.endswith("/index.json"):
        try:
            changed = [datetime.fromisoformat(i["last-modified"]) for i in json.loads(body)["directory"]["item"]]
        except (ValueError, KeyError, TypeError):
            return False
        return bool(changed) and max(changed) < datetime.now() - _SETTLED
    return True


class KeptFiles:
    """The disk. An application with its own storage passes a subclass as UnifiedProvider(kept_files=...)."""

    def __init__(self, directory: Optional[Path] = None):
        self.directory = directory or cache_directory()

    def _path(self, name: str) -> Path:
        return self.directory / (name + ".gz")

    def read(self, name: str, max_age: Optional[float] = None) -> Optional[bytes]:
        path = self._path(name)
        try:
            if max_age is not None and not 0 <= time.time() - path.stat().st_mtime < max_age:
                return None
            return gzip.decompress(path.read_bytes())
        except (OSError, EOFError, zlib.error):
            return None  # not kept, or damaged: it is downloaded again

    def keep(self, name: str, body: bytes) -> None:
        path = self._path(name)
        part = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            part.write_bytes(gzip.compress(body, 6))
            part.replace(path)
        except OSError:
            # A full or read-only disk only costs the next download.
            with contextlib.suppress(OSError):
                part.unlink()

    def drop_others(self, name: str, prefix: str) -> None:
        keep = self._path(name)
        for old in keep.parent.glob(f"{prefix}*.gz"):
            if old != keep:
                with contextlib.suppress(OSError):
                    old.unlink()
