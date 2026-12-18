# Sharia Screener

[![CI](https://github.com/iyhasan/Sharia-Screening/actions/workflows/ci.yml/badge.svg)](https://github.com/iyhasan/Sharia-Screening/actions/workflows/ci.yml)

AAOIFI-based Sharia compliance screening tool. Provides a CLI and a Python library for evaluating tickers against AAOIFI Shari’ah Standard No. 21 criteria.

## Features
- Sector/activity exclusions: an industry table keyed by SEC SIC code and Yahoo
  industry (`sharia_screener/data/industry_classification.json`), keywords, and a
  cited list of companies excluded by name (`sharia_screener/data/excluded_companies.json`)
- Weapons and defense makers are not excluded for that alone: they screen on their
  ratios and the result carries the review flag `weapons_review` (owner ruling 2026-12-17)
- Financial ratio screens (30% / 30% / 5% / 33.33%)
- Purification (wash) calculations
- Machine-readable JSON output + human-readable report
- Two methods, both must pass: debt and deposits against total assets (book) and against market cap
- Statements more than 18 months old are never screened (`stale_financials`)
- Explicit failure on missing or invalid data (no fabricated defaults)

## Install
```bash
pip install sharia-screener
```

## Environment configuration (CLI)
Copy `.env.example` to `.env` and set your defaults. The CLI reads these environment variables:
- `SHARIA_PROVIDER`
- `SHARIA_DATA_PATH`
- `SHARIA_SEGMENT_RULES_PATH`
- `SEC_USER_AGENT`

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

# Use unified provider (SEC + yfinance)
sharia-screener --ticker AAPL --provider unified \
  --segment-rules data/segment_rules.json \
  --sec-user-agent "Your Name contact@example.com"
```

The CLI prints one JSON result per ticker. A ticker whose data is missing or whose
data source fails gets `"status": "insufficient_data"`, never a verdict, with a reason
code (`missing_required_data`, `data_source_error` or `invalid_source_data`) and the
names of any missing inputs in `missing_inputs`.

### Unknown inputs

An input the data source does not report (for example interest income a filer does
not disclose) is **unknown, never 0**. The screens that need it are `unknown`, and:

- the verdict is never `compliant` while a screen it depends on is unknown: it is
  `insufficient_data` (reason `missing_required_data`), unless another screen fails,
  in which case `non_compliant` stands;
- purification is not given as a number, not even as a lower bound, when its input is unknown.
- one exception fails a screen whose input is unknown: when the known part of
  non-permissible income (prohibited segment revenue) is alone over 5% of total income,
  the `non_permissible_income` screen fails, though its ratio stays `null`.

Fields added alongside the existing ones (nothing was removed or renamed):

| Field | Content |
|---|---|
| `screens` | Headline, one entry per screen (`debt`, `deposits`, `non_permissible_income`, `tangible_assets`): the worse of the two methods' entries (`fail`, then `unknown`; the total-assets method's on a tie), with `status` (`pass` / `fail` / `unknown`), `ratio` (a fraction, 4 dp; `null` when unknown), `threshold`, `comparison` (`maximum` / `minimum`), `reason` (why it is unknown, else `null`) and `method` (which method the entry is from). |
| `methodologies.<method>.screens` | The same per method. A method's `status` can now also be `insufficient_data`. |
| `unknown_inputs` | One entry per unknown input: `input`, `reason`, `affects` (screens and/or `purification`). |
| `missing_inputs` | Names of the unknown inputs, now also on results that have a verdict. |
| `headline_basis` | `both_must_pass` (default): how the methods combine into the verdict (see Headline verdict and Choosing rulings). |
| `methodology_version`, `profile`, `rulings` | The rulebook version, the rulings profile and each decision's variant with its citations (see Choosing rulings). |
| `data_period` | `balance_sheet_date`, `income_period_end`, `screened_on`, `age_months`, `max_age_months` (18), `stale`. |
| `purification` | `status`: `computed`, `not_required` (no non-permissible income), `not_applicable` (not compliant) or `unknown`, with a `reason`. |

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

### Unified provider (SEC + yfinance)
The unified provider pulls **market data from yfinance** and **financials from SEC**, then applies documented heuristics for fields not explicitly reported. See `docs/ESTIMATES.md` for full details.

Output includes `methodologies.total_assets_method` (ratios vs total assets) and `methodologies.market_cap_method` (ratios vs market cap). Tangible assets always use **total assets** in both methodologies.

### Headline verdict

Owner ruling 2026-12-17: a stock is `compliant` only if **both** methods are compliant.
AAOIFI §3/4/2 and §3/4/3 state the debt and deposits limits against market
capitalisation; the total-assets (book) method must pass as well.

- Either method `non_compliant` → `non_compliant`, with the reason codes of every
  method that failed; the report's `Failed by:` line names each method and its codes.
- Otherwise either method `insufficient_data` → `insufficient_data`.
- Purification is computed only when the headline is `compliant`.
- A ratio exactly at a limit passes (maximums: not exceeding 30% / 30% / 5%; tangible
  assets: meeting 33.33%). The exact ratio is compared, so 30.00004% fails though it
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

Scholars differ on several points of the screen, so you pick the ruling you follow.
The rulebook, `sharia_screener/data/rulings.json`, lists each **decision point**, its
**variants** (each with its value, a short description and its citation, source and
clause) and named **profiles** that choose one variant per decision point.
`owner_default` (the default) is the owner's rulings of 2026-12-17 and gives the
behaviour described above.

| Decision point | Variants (default first) |
|---|---|
| `debt_threshold` | `aaoifi_30pct` |
| `deposits_threshold` | `aaoifi_30pct` |
| `non_permissible_income_threshold` | `aaoifi_5pct` |
| `tangible_assets_minimum` | `one_third_4dp` (0.3333), `exact_one_third`*, `thirty_percent`* |
| `headline_basis` | `both_must_pass`, `market_cap_only`, `total_assets_only`* |
| `limit_comparison` | `inclusive` (at the limit passes), `exclusive`* |
| `statement_age` | `max_18_months` |
| `purification_share_basis` | `equal_weight`, `normalized` (the other is always reported beside it) |
| `unknown_data` | `unknown_is_not_zero` |

\* No source cited yet (`pending_source` says why). You may choose one explicitly; the
result then says "no source cited" instead of a citation. No profile uses one.

```python
engine = ScreenEngine(provider, profile="owner_default",
                      rulings={"headline_basis": "market_cap_only"})
screen_ticker("AAPL", provider, rulings={"purification_share_basis": "normalized"})
```

```bash
sharia-screener --ticker AAPL --data data/example.json \
  --profile owner_default --ruling headline_basis=market_cap_only
```

An unknown profile, decision point or variant raises `ConfigurationError` (the CLI
exits with code 1). `ScreenEngine(provider, thresholds={...})` still sets limits
directly: a limit that differs from the profile's makes the result's profile `custom`,
and that limit is listed as "no source cited" rather than under an AAOIFI clause.

Every result states `methodology_version`, `profile` and, in `rulings`, each decision
point's `variant`, `overridden` (chosen apart from the profile), `value`, `description`, `citations` and `pending_source`; the text
report ends with the same. Under `market_cap_only` or `total_assets_only` both
methods are still computed and reported, but only the chosen one decides the verdict.
With `normalized` purification and no per-class share counts, purification is
`unknown` rather than the equal-weight amount.

Edit `data/segment_rules.json` to tune the prohibited/allowed keywords used on revenue segment names.

`review_flags` in the JSON (and "Review flags:" in the report) name things a person should check that do not change the verdict: `weapons_review` (weapons or defense maker), `industry_needs_revenue_check` (mixed industry; with no other industry match the stock is `insufficient_data`, `industry_unknown`) and `industry_unmapped`.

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
