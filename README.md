# Sharia Screener

[![CI](https://github.com/iyhasan/Sharia-Screening/actions/workflows/ci.yml/badge.svg)](https://github.com/iyhasan/Sharia-Screening/actions/workflows/ci.yml)

Checks whether a US-listed stock is Sharia compliant under AAOIFI Shari’ah Standard No. 21, from the
company's own SEC filings. A Python library and a command-line tool, free and open source.

**Just want to look up a stock? Use [TickerSafi](https://tickersafi.com).** It is a free website built on
this package: type a ticker and see the ruling and the figures behind it, with nothing to install. It
adds its own readings of single companies, so a result there can differ from the package's.

> **In development (0.x).** Rules, verdicts and the output format can change between
> versions. This is a screening aid, not a fatwa and not financial advice. Check a
> result with a qualified scholar before you rely on it.

## Known limitations
- Meant for companies that file 10-Ks, 20-Fs or 40-Fs with the SEC. Where the filings leave a needed
  figure unclear, the result is `insufficient_data`, not a guess. That was about 1 in 7 of 1,781
  US-listed companies checked with 0.6.0 and TickerSafi's company readings, Alphabet and Exxon among them.
- Sales inside a wider segment are not seen: a supermarket's alcohol and tobacco sales are
  not counted as non-permissible income, even when its coverage is `complete`. Such
  companies may carry the review flag `industry_needs_revenue_check`.
- Interest-bearing financing reported inside accounts payable is not counted as debt.
- The SEC's data feed can miss a company's latest reports, mostly for power and gas companies. The
  screen then uses the newest figures in the feed; `data_period` gives their date.
- The industry list and the non-permissible income rules are still under review.

## Features
- Sector/activity exclusions: an industry table keyed by SEC SIC code
  (`sharia_screener/data/industry_classification.json`) and keywords. No company is excluded by
  name: card networks such as Visa are excluded only by your own company reviews (below)
- Labor Department industry codes, which can exclude or flag a company but never clear it
  ([docs/INDUSTRY-SOURCES.md](https://github.com/iyhasan/Sharia-Screening/blob/main/docs/INDUSTRY-SOURCES.md))
- Your own readings of single companies where the SEC's code is too broad
  ([docs/COMPANY-REVIEWS.md](https://github.com/iyhasan/Sharia-Screening/blob/main/docs/COMPANY-REVIEWS.md)); the package ships none
- Weapons and defense makers are not excluded for that alone: they screen on their
  ratios and the result carries the review flag `weapons_review` (owner ruling 2026-12-17)
- Financial ratio screens (30% / 30% / 5% / 30%)
- Purification (wash) calculations
- Machine-readable JSON output + human-readable report
- Two methods, both must pass: debt and deposits against total assets (book) and against market cap
- Statements more than 18 months old are never screened (`stale_financials`)
- Explicit failure on missing or invalid data (no fabricated defaults)

## Install
```bash
pip install sharia-screener
```
Needs Python 3.9 or newer, and no other packages.

## Quick start
The SEC asks every program for a name and a contact email, so put in your own:
```bash
export SEC_USER_AGENT="Your Name you@example.com"
sharia-screener --ticker MSFT --provider unified
```
```python
from sharia_screener import UnifiedProvider, screen_ticker

result = screen_ticker("MSFT", UnifiedProvider())
print(result.status)   # compliant, non_compliant or insufficient_data
print(result.report)   # each check, its figures and the rules used
```

## Environment configuration (CLI)
Copy `.env.example` to `.env` and set your defaults. The CLI reads these environment variables:
- `SHARIA_PROVIDER`
- `SHARIA_DATA_PATH`
- `SHARIA_SEGMENT_RULES_PATH`
- `SEC_USER_AGENT`
- `SHARIA_SCREENER_CACHE` (optional): where SEC files are kept after the first read, `~/.cache/sharia-screener` by default. Safe to delete. In code, pass your own storage as `UnifiedProvider(kept_files=...)`.

> The SEC requires a descriptive User-Agent for API calls. You **must** set `SEC_USER_AGENT` (or pass `--sec-user-agent`) when using the unified provider.

## CLI usage
```bash
# Single ticker using local JSON data
sharia-screener --ticker AAPL --provider local --data data/example.json

# Inline JSON payload (no file required)
sharia-screener --ticker AAPL --provider local --json '{"companies": {"AAPL": {"profile": {...}, "financials": {...}}}}'

# Multiple tickers
sharia-screener --tickers AAPL,MSFT --provider local --data data/example.json

# Provide holdings (per-ticker share count; keys are case-insensitive, and a negative,
# non-numeric or above-outstanding count is refused)
sharia-screener --tickers AAPL,MSFT --provider local --data data/example.json --holdings '{"AAPL": 120, "MSFT": 50}'

# Use unified provider (official sources)
sharia-screener --ticker AAPL --provider unified \
  --segment-rules data/segment_rules.json \
  --sec-user-agent "Your Name contact@example.com"
```

The CLI prints one JSON result per ticker. A ticker whose data is missing or whose
data source fails gets `"status": "insufficient_data"`, never a verdict, with a reason
code (`missing_required_data`, `data_source_error` or `invalid_source_data`) and the
names of any missing inputs in `missing_inputs`.

### Funds and ETFs
```bash
sharia-screener --provider unified --fund SPUS --max-stocks 25
```
Lists what the fund held in its latest report to the SEC (Form N-PORT), the ruling of each stock, and the weight that is compliant, non-compliant, unknown or not a stock. It gives no verdict on the fund. `--max-stocks` screens only the largest; the rest are counted as unknown. In Python: `screen_fund("SPUS", UnifiedProvider(), max_stocks=25)`. See `docs/ETFS.md`.

### Unknown inputs

An input the data source does not report (for example interest income a filer does
not disclose) is **unknown, never 0**. The screens that need it are `unknown`, and:

- the verdict is never `compliant` while a screen it depends on is unknown: it is
  `insufficient_data` (reason `missing_required_data`), unless another screen fails,
  in which case `non_compliant` stands;
- purification is not given as a number, not even as a lower bound, when its input is unknown;
  with a proven range only the most that can be owed is given, marked `maximum`.
- one exception fails a screen whose input is unknown: when the known part of
  non-permissible income (prohibited segment revenue) is alone over 5% of total income,
  the `non_permissible_income` screen fails, though its ratio stays `null`.
- a second exception: an unclear figure that provably lies within a range is checked at
  both ends (`unclear_figures`, docs/ESTIMATES.md §6). If the worst end passes, the check
  passes; if the best end fails, it fails; otherwise it stays unknown. `decided_from_range`
  lists every check decided this way.

`non_permissible_income_coverage` says how much of non-permissible income was measured:
`complete` (interest income and the 10-K's segment revenue, as far as its segments show),
`lower_bound` or `unknown`.

Fields added alongside the existing ones (nothing was removed or renamed):

| Field | Content |
|---|---|
| `screens` | Headline, one entry per screen (`debt`, `deposits`, `non_permissible_income`, `tangible_assets`): the worse of the two methods' entries (`fail`, then `unknown`; the total-assets method's on a tie), with `status` (`pass` / `fail` / `unknown`), `ratio` (a fraction, 4 dp; `null` when unknown), `threshold`, `comparison` (`maximum` / `minimum`), `reason` (why it is unknown, else `null`) and `method` (which method the entry is from). |
| `methodologies.<method>.screens` | The same per method. A method's `status` can now also be `insufficient_data`. |
| `unknown_inputs` | One entry per unknown input: `input`, `reason`, `affects` (screens and/or `purification`). |
| `missing_inputs` | Names of the unknown inputs, now also on results that have a verdict. Each has its own reason in `unknown_inputs`. Figures that were found, and the checks they allow, are shown beside them; one failed check makes the result `non_compliant` whatever is missing; without a failure, a missing debt, income, assets, tangible assets or share count gives `insufficient_data`. |
| `headline_basis` | `both_must_pass` (default): how the methods combine into the verdict (see Headline verdict and Choosing rulings). |
| `methodology_version`, `profile`, `rulings` | The rulebook version, the rulings profile and each decision's variant with its citations (see Choosing rulings). |
| `data_period` | `balance_sheet_date`, `income_period_start`, `income_period_end`, `income_months` (under 12 for a new company with no annual report yet), `screened_on`, `age_months`, `max_age_months` (18), `stale`. |
| `purification` | `status`: `computed`, `not_required` (no non-permissible income), `not_applicable` (not compliant), `maximum` or `unknown`, with a `reason`. For `maximum` the exact amount is unknown and `maximum` holds the most that can be owed (`non_permissible_income`, `wash_percentage`, `wash_amount_per_share`, `investor_wash_amount`); the top-level `wash_*` fields stay `null`. |
| `decided_from_range` | One entry per check of a deciding method that a range decided: `check`, `method`, `status`, `threshold`, `input`, `low`, `high`, `low_ratio`, `high_ratio` and `why` (what each end is, from the filing). `high` is `null` when no upper bound was needed. The input stays in `unknown_inputs`, as its exact figure is unknown. |
| `screens.<name>.range` | Only on a check whose input has a range: the same ends and `decided`, also when they do not decide it. |

`ratios` values are `null` for a ratio whose input is unknown. The text `report` lists
`UNKNOWN inputs`, each screen's status and the purification status. With
`fail_on_insufficient_data=True` (the library default) an `insufficient_data` outcome
raises `UpstreamDataError` naming the unknown inputs in `missing_inputs`.

Exit codes: `0` every ticker got a verdict · `3` all results were printed but at least
one is `insufficient_data` · `1` a setup error (bad flags, missing data file or SEC
User-Agent) stopped the run · `2` invalid arguments.

## Data input format
The CLI supports a **local JSON** data source. See `data/example.json` for the expected structure.
Each company's `financials` must declare `balance_sheet_date` (`YYYY-MM-DD`), and
`income_period_end` when the income figures end on another date; without
`balance_sheet_date` the screen is `insufficient_data` (`statement_date_unknown`).

Template files live in `config/`:
- `config/supplemental.template.json`
- `config/segment_rules.template.json`

### Unified provider (official sources)
The unified provider reads only the bodies that publish the figures: the SEC for statements,
share counts, industry codes and closing prices, and the Federal Reserve for exchange rates.
There is no price for today. Where the balance-sheet date has none, the newest price of the 120 days
before it is used, with its own date; without one, the market cap is unknown.
See [docs/PRICE-SOURCES.md](https://github.com/iyhasan/Sharia-Screening/blob/main/docs/PRICE-SOURCES.md)
and [docs/ESTIMATES.md](https://github.com/iyhasan/Sharia-Screening/blob/main/docs/ESTIMATES.md). A paid price service can be passed as
`UnifiedProvider(prices=...)`; it needs `name` and `get_price_history`.

Output includes `methodologies.total_assets_method` (ratios vs total assets; named `aaoifi_book_method` before 2026-12-18, see `CHANGELOG.md`) and `methodologies.market_cap_method` (ratios vs market cap). Tangible assets always use **total assets** in both methodologies.

### Headline verdict

Owner ruling 2026-12-17: a stock is `compliant` only if **both** methods are compliant.
AAOIFI §3/4/2 and §3/4/3 state the debt and deposits limits against market
capitalisation; the total-assets method (30% of total assets, Bank Albilad Shari'ah
Board rule 505) must pass as well.

- Either method `non_compliant` → `non_compliant`, with the reason codes of every
  method that failed; the report's `Failed by:` line names each method and its codes.
- Otherwise either method `insufficient_data` → `insufficient_data`.
- Purification is computed only when the headline is `compliant`.
- A ratio exactly at a limit passes (maximums: not exceeding 30% / 30% / 5%; tangible
  assets: meeting 30%). The exact ratio is compared, so 30.00004% fails though it
  is reported rounded as `0.3000`. `docs/FLOWCHART.txt` has the full decision order.

### Statement age

Owner ruling 2026-12-17 (AAOIFI §3/4/5, Data reference period): statements may be at
most **18 months** old (decision point `statement_age` in `sharia_screener/data/rulings.json`).
The age runs from the older of the balance-sheet date and the income period end to the
screening date; exactly 18 months passes.

- Older → `insufficient_data`, reason `stale_financials`, whatever the ratios say.
- No balance-sheet date → `insufficient_data`, reason `statement_date_unknown`, with
  `statement_date` in `unknown_inputs`. It never passes.
- The dates and the age are in `data_period` and on the report's `Statements:` line.
- The screening date is today unless you pass one: `ScreenEngine(provider, today=date(2026, 12, 17))`.

### Choosing rulings

Scholars and standard-setters differ on several points of the screen, so you pick the
ruling you follow. `docs/RULINGS.md` sets out the positions and their sources. The
rulebook, `sharia_screener/data/rulings.json`, turns them into **decision points**,
each with named **variants** (a value, a short description and citations: source,
clause and page, marked "(mirror copy)" when the text was read only in a copy; a
position that is the owner's own cites only the owner's ruling, with any related clause
in its description), and
named **profiles** that choose one variant per decision point. `owner_default` (the
default) is the owner's rulings of 2026-12-17, 2026-12-23, 2026-12-30 and 2026-12-31 and gives the behaviour described above.

| Decision point | Variants (`owner_default` first) |
|---|---|
| `mixed_companies` | `permit_with_screens`, `forbid_any_riba` (sets the three riba limits to `zero`) |
| `sector_list` | `owner`; `aaoifi_named`†, `msci`†, `revenue_5pct`† |
| `debt_threshold` | `aaoifi_30pct`, `albilad_30pct`, `index_30pct`, `thirty_three_pct`, `msci_one_third`, `yasaar_one_third`, `ojk_45pct`, `zero` |
| `debt_scope` | `borrowings_and_finance_leases` (KMI), `borrowings` |
| `deposits_threshold` | the same, plus `none` (no deposits test) |
| `deposits_scope` | `cash_plus_interest_bearing_securities` (as the index providers), `cash_and_equivalents`; `interest_bearing_only`† |
| `non_permissible_income_threshold` | `aaoifi_5pct`, `five_pct`, `zero` |
| `npi_denominator` | `revenue` (what the providers give as `total_income`), `revenue_plus_interest` (revenue plus SEC interest income outside it; unknown when that is); `total_income`† |
| `npi_scope` | `interest_and_prohibited_revenue`; `include_noncompliant_dividends`† |
| `tangible_assets_minimum` | `thirty_percent`, `exact_one_third`, `one_third_4dp` (0.3333), `kmi_25pct`, `majority_51pct`, `none_operating_company`, `no_test` |
| `tangible_scope`, `tangible_value` | `physical_only`, `physical_and_named_rights`; `book`; `assets_benefits_rights`†, `market`† |
| `liquid_assets_maximum` | `no_test`; `msci_70pct`†, `yasaar_50pct`†, `fr_ir_67pct`† |
| `price_vs_liquid_assets` | `no_test`; `kmi`†, `usmani_hanafi`† |
| `headline_basis` | `both_must_pass`, `market_cap_only`, `total_assets_only`, `either_may_pass`; `enterprise_value`†, `larger_of_mcap24_total_assets`† |
| `market_cap_date` | `statement_date`, `provider_current`, `average_24m_daily` (FTSE IdealRatings), `average_36m_month_end` (MSCI M-Series); `average_12m`†, `average_24m`†, `average_36m`† |
| `limit_comparison` | `inclusive`, `exclusive`, `exclusive_maximums` (KMI), `exclusive_debt_deposits` (FTSE Yasaar). A zero limit always fails any amount. |
| `statement_age` | `max_18_months` |
| `income_period` | `year_to_date` |
| `purification_base` | `prohibited_income_per_share`; `dividend_ratio`† |
| `purification_gains` | `none`; `average_interest_pct`† |
| `purification_share_basis` | `equal_weight`, `normalized` (the other is always reported beside it) |
| `unclear_figures` | `decide_from_range`, `stay_unknown` |
| `undisclosed_interest` | `fed_rates_doubled`, `fed_rates`, `stay_unknown` |
| `unknown_data` | `unknown_is_not_zero` |

† **Unsupported**: the position needs data the providers do not give, or a definition
the source does not state (an average market cap of unstated frequency, enterprise value, receivables, share price, dividends received, capital gains,
intangibles, interest-bearing cash apart from other cash, income beyond revenue and interest). Choosing one raises `ConfigurationError`; the
screener never computes something else in its place. A variant whose source is not yet
cited would carry `pending_source`, could only be chosen explicitly, and would be
cited as "no source cited".

| Profile | What it follows | Main departures from its source (all are stated in each result) |
|---|---|---|
| `owner_default` | The owner's rulings of 2026-12-17, 2026-12-23, 2026-12-30 and 2026-12-31 | — |
| `owner_lenient` | The project's own looser set, not a scholar's: named rights count, either base may pass, unreported interest is estimated (docs/ESTIMATES.md §9) | — |
| `aaoifi_ss21` | SS 21 as written: market cap decides, 30% tangible minimum (cl. 3/19) | deposits are all cash (either way); revenue as total income (stricter); physical assets at book value |
| `sp_djim` | S&P Shariah / DJIM: under 30% of market cap, 5% income, no tangible test; cash plus securities | **looser**: sector list (cannabis, gold trading); statement-date market cap, not 36/24-month averages; deposits either way |
| `msci` | MSCI Islamic: 33.33% of total assets; cash plus securities | **looser**: no 70% liquid-assets cap; sector list (defense, cannabis); deposits either way |
| `msci_m` | MSCI Islamic M-Series: 33.33% of the 36-month month-end average market cap; cash plus securities | **looser**: no 49% liquid-assets cap; sector list (defense, cannabis); deposits either way; SEC share counts, not MSCI's |
| `ftse_yasaar` | FTSE Yasaar: under 33.333% of total assets; cash plus securities | **looser**: no 50% liquid-assets cap; sector list (defense, non-halal food); deposits either way |
| `sc_malaysia` | SC Malaysia: under 33% of total assets | **looser**: dividends from non-compliant holdings not counted; sector list (non-halal food) |
| `kmi` | Pakistan KMI: under 33% of total assets, illiquid assets at least 25%; finance leases count as debt | **looser**: no share-price test; right-of-use assets count as tangible; non-compliant dividends, hire purchase and preference shares not counted |
| `al_rajhi` | Al Rajhi board: debt 33%, no deposits test | stricter only: total assets instead of enterprise value; owner's sector table |
| `albilad` | Albilad rule 505: 30% of total assets | **looser**: no 5%-of-expenses interest test |
| `ojk` | Indonesia OJK: debt 45% of total assets, no deposits test | **looser**: sector list (non-halal food); revenue as total income (stricter) |
| `fr_idealratings` | FR IdealRatings: 30% of market cap; cash plus securities | **looser**: no 67% liquid cap; statement-date market cap, not a 12-month average; deposits either way |
| `pure_no_riba` | IIFA Res. 63, the Permanent Committee, Ibn Baz, al-Usaimi: no riba at all | any cash fails, as all cash counts as deposits; stricter than al-Usaimi on non-riba income |

Every profile except `owner_default` uses the owner's sector table and 18-month statement
age. Each departure starts with which way it cuts (`Stricter`, `Looser` or `Either way`)
and is in `rulings.<point>.profile_deviation` and in a "Not the profile source's own
method" sentence at the end of the report, followed by "Can be looser than the source of
profile ... on:" listing the points that may pass a stock the source would fail.

**Market-cap date.** `provider_current` divides by the data provider's market cap on
the screening day. A local JSON file gives `statement_date` its `market_cap` only when its
`market_cap_date` is the balance-sheet date, and must state `interest_bearing_securities` and `finance_leases` (0 if
none) or deposits and debt are unknown. The others need `UnifiedProvider` and build it from a closing price times the SEC shares-outstanding count.
The SEC's prices give `statement_date` only; the two averages, and `provider_current`, are unknown without a price
service of your own:

- `statement_date`: the close of the balance-sheet date, or of the last trading day before it, times the latest count on or before it (at most 120 days earlier).
- `average_36m_month_end`: the mean of the last close of each of the 36 whole months
  before the screening month, each with the latest count on or before it.
- `average_24m_daily`: the mean over every close from 24 months before the screening day
  to the day before it.

Each count is multiplied by every split after its own date, so a pre-split price never
meets a post-split count. Only the first filing to report a count is read (later filings
restate it for splits), and a count with a split between its date and its filing is not
used. A multi-class issuer's statement-date count is every class from that period's 10-K
or 10-Q in the screened class's units by economic weight (`share_classes.json`); its
averages are unknown. A missing price or count leaves the market cap unknown, so the
market-cap method is `insufficient_data`; today's figure is never put in its place.
`result.market_cap_basis` and the report give the method, value, date or window, and the
price and share-count inputs.

```python
engine = ScreenEngine(provider, profile="msci")
engine = ScreenEngine(provider, rulings={"headline_basis": "market_cap_only"})
screen_ticker("AAPL", provider, profile="kmi", rulings={"purification_share_basis": "normalized"})
```

```bash
sharia-screener --ticker AAPL --data data/example.json \
  --profile aaoifi_ss21 --ruling limit_comparison=exclusive
```

An unknown profile, decision point or variant raises `ConfigurationError` (the CLI
exits with code 1), and so does an override that contradicts another it implies
(`mixed_companies=forbid_any_riba` with a non-zero debt limit).
`ScreenEngine(provider, thresholds={...})` still sets limits directly: a limit that
differs from the profile's makes the result's profile `custom`, and that limit is listed
as "no source cited" rather than under an AAOIFI clause.

Every result states `methodology_version`, `profile` and, in `rulings`, each decision
point's `variant`, `overridden` (chosen apart from the profile), `value`, `description`,
`citations`, `pending_source` and `profile_deviation`; the text report ends with the
same. `citations` also names the deposits scope used and, when the total-assets method
decides, Albilad rule 505. Under `market_cap_only` or `total_assets_only` both
methods are still computed and reported, but only the chosen one decides the verdict.
A limit of `none` passes its screen with the reason "no limit under ...". With
`normalized` purification and no per-class share counts, purification is `unknown`
rather than the equal-weight amount.

Edit `data/segment_rules.json` to tune the prohibited/allowed keywords used on revenue segment names.

`review_flags` in the JSON (and "Review flags:" in the report) name things a person should check that do not change the verdict: `weapons_review` (weapons or defense maker), `industry_needs_revenue_check` (mixed industry; with no other industry match the stock is `insufficient_data`, `industry_unknown`), `industry_unknown` (the business is unknown, but a failed check already decides) and `industry_unmapped`.

## Library usage
```python
from sharia_screener import LocalJsonProvider, ScreenEngine

provider = LocalJsonProvider("data/example.json")
engine = ScreenEngine(provider=provider)
result = engine.screen("AAPL")
print(result)

# For an insufficient_data result instead of an exception when data is missing
# or a data source fails (ConfigurationError is still raised):
# result = engine.screen("AAPL", fail_on_insufficient_data=False)
```

### Convenience API
```python
from sharia_screener import screen_ticker, screen_many, LocalJsonProvider

provider = LocalJsonProvider("data/example.json")
print(screen_ticker("AAPL", provider))
print(screen_many(["AAPL", "MSFT"], provider))
```

### Exceptions
The package raises explicit exceptions on configuration, upstream data, and validation failures:
- `ConfigurationError`
- `UpstreamDataError`
- `ValidationError`

Catch `ScreeningError` to handle all screening failures.

## Common failure modes
- Missing or invalid local JSON data
- Missing `SEC_USER_AGENT` when using the unified provider
- Upstream SEC data unavailable or incomplete for a ticker

## License
MIT
