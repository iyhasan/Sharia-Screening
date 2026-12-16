# Recorded provider payloads

Real SEC and Yahoo Finance responses for AAPL, MSFT, NVDA and GHC. The `test_recorded_*.py`
tests serve them through `tests/recorded.py`, which patches only `SecXbrlSource._fetch_json`
and `yfinance.Ticker`, so the parsing code runs unchanged and offline.

**Recorded 2026-12-15** with yfinance 1.8.0.

| File | Source | Kept |
|---|---|---|
| `sec_company_tickers.json` | `www.sec.gov/files/company_tickers.json` | the four tickers |
| `sec_companyfacts_<t>.json` | `data.sec.gov/api/xbrl/companyfacts/CIK<cik>.json` | the tags `get_financials` reads; entries ending on or after 2025-01-01, else a tag's latest two; no `frame` key |
| `sec_submissions_<t>.json` | `data.sec.gov/submissions/CIK<cik>.json` | name, SIC, and recent filings up to the latest 10-K/10-Q |
| `yahoo_<t>.json` | `yf.Ticker(t).info`, `.balance_sheet`, `.financials` | the info keys and statement rows `YFinanceSource` reads, all columns, NaN as `null` |

The Yahoo files' `Operating Revenue` row and `impliedSharesOutstanding` were added later on
2026-12-15 from live data (same statement columns).

The AAPL and MSFT companyfacts files were first recorded on 2026-12-14; re-recording on
2026-12-15 left them byte-identical.

## Re-recording

Needs network and an SEC User-Agent (`Name email@example.com`). The script reads only the
`SEC_USER_AGENT=` line of the given `.env` and never prints it. It sleeps between SEC
requests to stay under SEC's 10 requests/second.

```bash
.venv/bin/python scripts/record_provider_fixtures.py --env /path/to/.env
```

Pass tickers to record others. Re-recording changes the figures, so update the expected
values in `tests/test_recorded_*.py` and this file's date. Each such change is worth a look:
a moved figure can mean a parsing change, not just a new filing.
