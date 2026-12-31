# Recorded provider payloads

Real SEC and Yahoo Finance responses for AAPL, MSFT, NVDA, GHC, GOOGL, BRK-B, AKAM, WMT and ANET, and for the
sector-excluded TAP (Molson Coors, a brewer) and LVS (Las Vegas Sands, a casino operator). The `test_recorded_*.py`
tests serve them through `tests/recorded.py`, which patches only `SecXbrlSource._fetch_json`,
`SecXbrlSource._fetch_text` and the price source, so the parsing code runs unchanged and offline.

**Recorded 2026-12-15** with yfinance 1.8.0.

**Changed 2026-12-31 (Yahoo Finance removed):** the `yahoo_<t>.json` files are gone. The recorded
price histories stay as test data for a price service passed by the user, renamed
`price_history_<t>.json` and `foreign/<t>/prices.json`; they came from Yahoo Finance and are not
part of the package. The notes below are the record of how each file was made. The recording
scripts in `scripts/` still ask Yahoo and no longer match the code.

| File | Source | Kept |
|---|---|---|
| `sec_company_tickers.json` | `www.sec.gov/files/company_tickers.json` | the recorded tickers |
| `sec_companyfacts_<t>.json` | `data.sec.gov/api/xbrl/companyfacts/CIK<cik>.json` | the tags `get_financials` reads; entries ending on or after 2025-01-01, else a tag's latest two; no `frame` key |
| `sec_submissions_<t>.json` | `data.sec.gov/submissions/CIK<cik>.json` | name, SIC, and recent filings up to the latest 10-K/10-Q, plus the latest annual filing if it comes later in the list |
| `sec_filing_index_<t>.json` | `www.sec.gov/Archives/edgar/data/<cik>/<accession>/index.json` of the latest annual filing (`FILING_TICKERS`: all but TAP and LVS) | the directory name and its `.xml` file names |
| `sec_filing_<t>.xml` | that filing's extracted XBRL instance, `<primary>_htm.xml` | the facts of `READ_CONCEPTS` in `sec_filing_source.py` with their contexts and units; re-serialized, so namespaces used only in QName values (`srt:`, the filer's prefix) are no longer declared |
| `sec_structure_<t>.xml`, `sec_structure_index_<t>.json` | the balance-sheet filing's calculation linkbase (`*_cal.xml`, or the `.xsd` that embeds it for MSFT) and its file name, for `STRUCTURE_TICKERS` | the balance sheets' links only |

The Yahoo files' `Operating Revenue` row and `impliedSharesOutstanding` were added later on
2026-12-15 from live data (same statement columns).

The AAPL and MSFT companyfacts files were first recorded on 2026-12-14; re-recording on
2026-12-15 left them byte-identical.

**Added 2026-12-16:** every GOOGL file, the `sec_filing_*` files, `reportDate` in the AAPL, GHC and GOOGL
submissions files, and the GHC submissions entry for its 10-K (AAPL and GHC with
`--filings-only`, which leaves their companyfacts and Yahoo files as recorded on 2026-12-15).

**Added 2026-12-17:** every BRK-B file; the MSFT and NVDA filing index and instance
(`--filings-only`, which also re-recorded their submissions files). The provider now reads
the latest 10-K for every ticker to check that a companyfacts share count is not one class.

**Changed 2026-12-17 (tangible assets, real assets only):** companyfacts files keep only the tags
`get_financials` now reads: `NetTangibleAssets`, receivables, `Goodwill`, `IntangibleAssets` and
`InventoryFinishedGoods` were dropped. The new property and inventory tags (`FinanceLeaseRightOfUseAsset`
for AAPL, MSFT, GHC and GOOGL, GOOGL's combined PP&E and finance-lease tag, GHC's
`InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings`) were added from live companyfacts.
They keep only facts filed on or before each file's latest earlier `filed` date, so every other figure stays as recorded. The
Yahoo files lost the `Net Tangible Assets` row and gained `Net PPE` and `Inventory` from live data
(same statement columns).
**Added 2026-12-17 (later):** every TAP and LVS file. Their screen stops at the profile
(SEC `sic`/`sicDescription` + Yahoo `industry`), so no annual filing is recorded for them;
their companyfacts and Yahoo statements are recorded as for the others, but the tests make
`get_financials` fail to show the verdict needs none.
`tests/test_recorded_excluded.py` checks TAP (SIC 2082 + "Beverages - Brewers") and LVS
(SIC 7011 Hotels & Motels, mixed, + "Resorts & Casinos") come out `prohibited_activity`.

**Added 2026-12-20 (debt and deposits tag table):** every AKAM (convertible notes only), WMT
(finance leases as their own lines) and ANET (no debt tag; liabilities add up without one) file.
The companyfacts files of the other recorded tickers gained the debt, liability and investment
tags of `sharia_screener/data/balance_sheet_tags.json` from live companyfacts, keeping only facts
filed on or before each file's latest earlier `filed` date, so every other figure stays as recorded.
TAP and LVS were left as they were: their screen never reads financials.

**Added 2026-12-20 (market_cap_date):** `yahoo_history_<t>.json` (daily `Close` with
`auto_adjust=False`, split-adjusted but not dividend-adjusted, and splits, 2023-06-01 to
2026-12-17) and `sec_share_history_<t>.json` (companyfacts `dei:EntityCommonStockSharesOutstanding`
and `us-gaap:CommonStockSharesOutstanding`, entries ending 2023-01-01 to 2026-12-17, no
`frame` key) for NVDA (10-for-1 split on 2024-06-10) and AAPL, recorded with
`scripts/record_market_cap_fixtures.py`. `tests/test_market_cap_date.py` merges the share
tags into the companyfacts it serves and adds `history()` to the recorded Yahoo ticker.

**Added 2026-12-30 (foreign filers):** `foreign/<t>/` for BABA (20-F, us-gaap, yuan), BHP (20-F, IFRS,
US dollars), CVE (40-F and 6-K, IFRS, Canadian dollars) and HMC (20-F, IFRS, yen), recorded with
`scripts/record_foreign_fixtures.py`. `manifest.json` maps each SEC address the provider asked for to its
file; `yahoo.json` holds the info keys, daily closes, splits and currency closes. Instances keep the balance
sheet, revenue, interest, share-count and cover-page facts; linkbases keep the balance-sheet roles.
`tests/recorded_foreign.py` serves them; price histories were recorded for a screen on 2026-12-17.

## Re-recording

Needs network and an SEC User-Agent (`Name email@example.com`). The script reads only the
`SEC_USER_AGENT=` line of the given `.env` and never prints it. It sleeps between SEC
requests to stay under SEC's 10 requests/second.

```bash
.venv/bin/python scripts/record_provider_fixtures.py --env /path/to/.env
```

Pass tickers to record others; recording some keeps the others in `sec_company_tickers.json`.
`--filings-only` records just the submissions and, for the tickers in `FILING_TICKERS`, the
latest annual filing. Re-recording changes the figures, so update the expected
values in `tests/test_recorded_*.py` and this file's date. Each such change is worth a look:
a moved figure can mean a parsing change, not just a new filing.

**Added 2026-12-20 (interest income tags):** `InvestmentIncomeInterestAndDividend` (AAPL, MSFT),
`InvestmentIncomeNet` (MSFT) and `InterestIncomeOther` (GOOGL) from live companyfacts, keeping
only facts filed on or before each file's latest earlier `filed` date, so every other figure
stays as recorded. The segment reader uses the `sec_filing_*.xml` instances as recorded.

**Added 2026-12-30 (ranges):** `sec_structure_*` for MSFT, GOOGL, BRK-B and AKAM, with
`--structure-only`, for the latest filing in each recorded submissions file; nothing else was re-recorded.

**Added 2026-12-30 (figures companyfacts lacks):** `gap_<t>_<period>.xml`, trimmed XBRL instances of
the filings cited in `sharia_screener/data/filed_figures.json` (plus IDXX and COST), with every fact of
the concepts those entries read, whatever its dimensions or period, and `gap_labels_<t>.xml`, the
`InterestAndOtherIncome` labels of IDXX, FAST and COST. Recorded with
`scripts/record_filing_gap_fixtures.py`; used by `tests/test_filing_gaps.py`.
