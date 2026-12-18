from datetime import date

import pytest

from sharia_screener import screening

# Every fixture's statements are dated; a fixed screening date keeps their age, and so
# every verdict, from changing as the calendar moves on.
SCREENING_DATE = date(2026, 12, 17)


@pytest.fixture(autouse=True)
def fixed_screening_date(monkeypatch):
    monkeypatch.setattr(screening, "_today", lambda: SCREENING_DATE)
