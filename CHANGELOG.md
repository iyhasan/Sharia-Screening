# Changelog

Methodology changes are listed with the decision point (`sharia_screener/data/rulings.json`)
or tracker record they implement. Results carry `methodology_version`.

## 0.6.0 (2027-01-01)

`methodology_version` is `aaoifi-ss21+owner-2027-01-01`.

### Added

- A mixed company review may cite the share of sales a filing states ("alcoholic beverages accounted
  for 8.8% of restaurant sales") with the sales it is a share of. See `docs/COMPANY-REVIEWS.md`.

### Changed

- A company whose business is not confirmed (`industry_unknown`) now carries the debt, deposits and
  tangible-asset checks in `screens`, and both measures in `methodologies`. It is still `insufficient_data`, and its income check is
  `unknown`: interest was counted, what the business sells was not. That holds for the income
  check of a company another check already fails, too.
- A company with several share classes gets a market cap where its annual report shows that they share
  the profit equally: one earnings per share for the year, over the shares of all of them (ASC
  260-10-45-60). Otherwise its weights still have to be on file, or the market cap is unknown.
- Where the SEC has no closing price for the balance-sheet date, the newest price of the 120 days before
  it is used, with its own date: a close, or the price insiders traded at (Form 4) when that is newer.
  Before, the market cap was unknown. See `docs/PRICE-SOURCES.md`.
- A company that listed after its balance sheet gets a market cap: the IPO price times the shares
  outstanding when the IPO closed, as its prospectus and its report on the closing state them. Shares a
  subsidiary holds, and classes without dividends, are left out. Unclear wording stays unknown.
- Share counts are refused when no price from on or before both dates is known, as a split between the
  count and the price would go unseen. A price move as large as a split's between them is accepted only
  when the company's own share counts on both sides of it are within 15% of each other.
- More share counts are read. A class with no shares outstanding needs no weight, a balance-sheet total
  may be rounded, a count repeated on the cover counts once, and one named class that is all the shares
  on the balance sheet counts as the only class. Yearly averages per class that add up to the one
  average also show that the classes share the profit.
- Total assets are read from the other side of the balance sheet (liabilities and equity, the same
  figure) when a filing gives `Assets` only per segment.
- In a report filed together with a subsidiary (Cinemark), the listed company's own figures are read
  when the cover page shows which they are. Otherwise they stay unknown.
- Debt or deposits of 0 pass against a market cap that is unknown: 0 is 0% of any market cap.
- A revenue line named for what it leaves out (Snap-on's "Product And Services Excluding Financial Services") no
  longer counts as that activity, and a minimum above the company's whole income decides nothing.
- Prohibited segment revenue that is only partly counted (overlapping segments, or a segment that also holds
  "other" business) makes non-permissible income a range. It passes only if the most it can be is within
  the limit, and purification is a maximum. Before, the minimum was screened as if it were the whole.
- Price files take less memory: reading a year of closing prices peaks at 132 MiB instead of 468, with the
  same prices.

## 0.5.1 (2026-12-31)

No rule changed: `methodology_version` stays `aaoifi-ss21+owner-2026-12-31.2`.

### Added

- `UnifiedProvider(kept_files=...)` takes a `KeptFiles` of the application's own, so it can keep
  the SEC files where it likes, such as a database.

### Changed

- SEC files are kept on disk after the first read (`~/.cache/sharia-screener`, or
  `SHARIA_SCREENER_CACHE`), and price files are read faster:
  a repeat screening took 1.6 seconds instead of 9.5. Filed documents
  are kept for good. A company's figures are downloaded again once it files a new or amended report,
  and daily. The list of filings is always asked of the SEC. No ruling changed in the 24 stocks compared.

## 0.5.0 (2026-12-31)

`methodology_version` is `aaoifi-ss21+owner-2026-12-31.2`; 0.4.0, released the same day, had no `.2`.

### Added

- A company fresh from its IPO is screened on the statements in its prospectus until its first
  report (docs/ESTIMATES.md section 8). Anthropic (ANT) is `non_compliant` instead of
  `insufficient_data`: interest income was 9.4% of 2025 revenue.
- `prohibited_sales` in a `mixed` company review: the prohibited sales, or a wider line that holds
  them, as the company's own filing publishes them. They count toward the 5% income check as an
  exact figure or a range, for the cited period only. A proposed entry can only fail a stock.
  An approved `mixed` entry without them no longer clears a stock (docs/COMPANY-REVIEWS.md).
- Profile `owner_lenient`, the project's own looser set beside the default: patents, brands,
  licenses and software count as real assets (`tangible_scope=physical_and_named_rights`), debt and
  deposits may pass against market cap or total assets (`headline_basis=either_may_pass`), and
  the interest estimate below has no added margin (`undisclosed_interest=fed_rates`).
  Defaults do not change (docs/ESTIMATES.md section 9).
- `screen_fund` and `--fund` list what an ETF holds, from its latest SEC Form N-PORT, with each
  stock's ruling and the weight that is compliant, non-compliant, unknown or not a stock. No verdict
  is given on the fund. `--max-stocks` and `known` limit how many stocks are screened (docs/ETFS.md).

### Changed

- Interest income a filing does not give is estimated instead of ending in `insufficient_data`: all
  its cash and investments at the Federal Reserve's highest rate of each month, doubled
  (`undisclosed_interest=fed_rates_doubled`). It can pass the income check, never fail it. The result
  lists it in the new `estimated_inputs`, and the amount to give away is marked `estimated`.
  `stay_unknown` restores the old behaviour (docs/ESTIMATES.md section 10).
- A failed check decides even while the business is unknown: `non_compliant` instead of
  `insufficient_data`, with the review flag `industry_unknown`.
- No company is excluded by name any more. The seven that were (Visa, Mastercard, American Express,
  Lockheed Martin, Elbit, Boeing, Caterpillar) are screened like any other unless your company
  reviews exclude them (docs/COMPANY-REVIEWS.md). `excluded_companies.json` is gone.
- A foreign filer's leases that no balance-sheet line shows are no longer counted as none: debt with
  leases is a range up to the lease liabilities in the notes, or has no high end when the data gives
  none (docs/ESTIMATES.md section 7). No ruling changed in the 661 stocks compared.

### Fixed

- Reports missing from SEC's data feed are read from the filings. Of 22 stocks that were one or two
  quarters behind (Duke, NextEra, Ross), all now use the latest quarter; no verdict changed.
- A 10-K that covers a company and its subsidiaries (Duke, Southern) gives the company's own share
  count, once the average shares behind its earnings per share confirm it. Sixteen utilities are
  `non_compliant` under AAOIFI instead of `insufficient_data`: debt is 74% or more of market cap.
- 55 standard debt tags that were ignored now count, such as `ShortTermBankLoansAndNotesPayable`.
  Colgate's debt is 46.1% of assets, not 42.9%, so it is `non_compliant` instead of `compliant` under
  `ojk`. Nordson and Block become `insufficient_data` under some profiles. No stock became compliant.
- Minority interests no longer raise the upper bound of unclear debt where the balance sheet proves
  total liabilities.

## 0.4.0 (2026-12-31)

### Changed

- **Yahoo Finance is gone** (owner's decision 2026-12-31). Prices come from the SEC's
  fails-to-deliver files and Form 13F data sets, exchange rates from the Federal Reserve, and the
  industry from the SEC. The package has no dependencies. Verdicts change: where neither SEC
  source has a price for the exact day, the market cap is unknown. There is no price for today, so
  `market_cap_date=provider_current` and the two averages need a price service passed as
  `UnifiedProvider(prices=...)`.
- Shares outstanding are unknown when the SEC filing gives no complete count.
- Yahoo's industry names ("Software - Infrastructure") are no longer known. A local JSON file that
  uses them gives `insufficient_data`: use the SEC's name for the industry, or `sic_code`.
- Of 661 stocks, 37 that only Yahoo's label or sector excluded are no longer excluded for what they
  do. None became compliant: brokers, fund managers, exchanges, Ambev, Diageo and others are
  `insufficient_data`; PayPal and a few whose SEC code is permitted are screened on their figures.

### Removed

- The old prototype in `src/` and its scripts. They were never part of the package.

### Added

- `company_reviews` (`screen_ticker`, `screen_many`, `ScreenEngine`, `--company-reviews`): your own
  readings of single companies where the SEC's industry code is too broad. The package ships none,
  and such companies are `insufficient_data` without one (`docs/COMPANY-REVIEWS.md`).
- Labor Department industry codes (Form 5500), matched on the company's US tax number (`ein` in the
  profile). They can exclude or flag a company, never clear it (`docs/INDUSTRY-SOURCES.md`).
  Verdicts change: Humana, Las Vegas Sands, MGM, Constellation Brands and Synchrony are
  `non_compliant`.
- Aircraft, engine and guidance SIC codes (3720, 3721, 3724, 3728, 3812) carry `weapons_review`.

## 0.3.0 (2026-12-31)

### Added

- **Finance leases count as debt** (owner ruling 2026-12-31, decision point `debt_scope`, default
  now `borrowings_and_finance_leases`; it was `borrowings`, which stays selectable). Verdicts
  change. `owner_default` and `pure_no_riba` follow it; the profiles of sources that do not name
  leases keep `borrowings`. Local JSON files need `finance_leases` (0 if none) for a verdict
  under the default rulings. Borrowings that fail the limit alone fail it even when the leases
  are unknown.
- **One failed check decides** (owner ruling 2026-12-31). A stock that fails a check is
  `non_compliant` even when a required figure is missing; it was `insufficient_data`.
- **Companies without an annual report** (owner ruling 2026-12-31, decision point
  `income_period`, default `year_to_date`). Income comes from the latest 10-Q for the year so
  far, at least six months, never scaled up. `data_period.income_months` gives the months, and
  `purification.covers` says that the amount is not for a full year. `annual_only` keeps the
  income unknown, as before.
- **Checks decided from a range** (owner ruling 2026-12-30, decision point `unclear_figures`,
  default `decide_from_range`). Debt, deposits, non-permissible income or tangible assets that
  are unclear in the filing but provably within a range are checked at both ends: the worst
  passing passes, the best failing fails, anything between stays unknown. Verdicts change from
  `insufficient_data`. `decided_from_range` gives each range with its source, and purification
  gets the status `maximum`. `stay_unknown` keeps the old behaviour. The unified provider reads
  the filing's linkbases for it, up to six more SEC requests for a stock with an unclear figure.
- Foreign companies that file 20-F or 40-F are read, with 6-K balance sheets where they
  carry XBRL (docs/ESTIMATES.md section 7). IFRS statements are read from the filing itself
  with a documented tag table (`sharia_screener/data/ifrs_tags.json`); debt is known only
  when every liability line is accounted for and the lines add up to the filed total.
- Statements in another currency are converted to US dollars for the market-cap ratios and
  the purification amount. `market_cap_basis.statement_currency` and
  `Financials.statement_currency` give the rate, date and source; with no rate they are unknown.
- Market cap of depositary shares uses the filed ratio of ordinary shares to one depositary
  share, and is unknown when there is none or when the result is over 10% from Yahoo's count.
- `sharia_screener.guide.rules_guide()` and `sharia-screener --guide` explain each rule in
  plain words, say which are this project's own choices rather than a scholar's ruling, and
  link the sources, including those that rule otherwise. No verdict changes.

### Changed

- A missing required figure no longer hides the figures that were found. The unified
  provider returns `Financials` with `None` for what is missing (`missing_required` names
  it) instead of raising, so the result shows every figure, the checks they allow and one
  reason per missing figure. The engine still raises `UpstreamDataError`
  under `fail_on_insufficient_data=True`; `provider.get_financials()` itself no longer does.

### Methodology

- Figures companyfacts leaves out are read from the filing of the same date or period
  (`sharia_screener/data/filed_figures.json`, cited by hand): property for GE, GEV, AEP, URI
  and VTR, cash for CVX and TGT, interest income for CVX, and interest upper bounds for CMI,
  MPWR and MSFT. `InterestAndOtherIncome` is interest income when the filer shows it as
  "Interest income" alone (IDXX, FAST).

### Fixed

- Debt tags that do not show all of the debt are no longer taken as all of it. VTR's 17m of
  commercial paper was read as its whole debt beside 12,437m on its balance sheet, which
  could have made it compliant. `DebtLongtermAndShorttermCombinedAmount` is now read, and an
  instrument, short-term or lease tag alone is only a low end unless the balance sheet shows
  there is no other debt (docs/ESTIMATES.md section 4b, rule 8).
- A us-gaap 20-F or 40-F filer's debt is unknown when no tag totals its long-term debt.
  Alibaba's convertible notes alone would have been read as all its debt.
- Debt due within a year was counted twice when a filer tags it as both `ShortTermBorrowings` and
  `LongTermDebtCurrent`. LITE read 37.9% of total assets and failed; it is 19.2%.
- Homebuilders' land and houses were counted as no inventory, so DHI failed the tangible-assets
  minimum at 2.00%. `InventoryRealEstate` and `InventoryOperativeBuilders` are now read, and parts
  of such inventory without a total are unknown, not none.
- A foreign shipping company's ships (`ifrs-full:Ships`) count as property.
- Annual income was missing (CRWD, VLO) or years old (TJX, DUK) for filers that tag their
  revenue as `RevenueFromContractWithCustomerIncludingAssessedTax` or
  `RegulatedAndUnregulatedOperatingRevenue`; both are now read, after `Revenues`.
- XOM had no annual income or annual filing after its 2026-07-01 reorganisation: a cited
  table now links a successor registrant to its predecessor's 10-Ks, used only when both
  report the same year-end total assets.
- GOOG and GOOGL had no statement-date market cap: their 10-Qs name class C differently from
  the 10-K. The name is now a cited alias in `share_classes.json`.
- Two interest upper-bound tags are added instead of the smaller one standing for both, and
  interest income is 0 only when all of them are 0. One could be 0 beside a separate line of
  interest, which would have counted as no interest.

## 0.2.0 (2026-12-24)

In development: versions start with 0 until the methodology is signed off. This replaces
2026.3.8, whose command line crashed and which could call a casino operator compliant.

### Breaking

- `methodologies.aaoifi_book_method` is renamed `methodologies.total_assets_method`, and
  `screens.<name>.method` reports the new name. AAOIFI SS 21 §3/4/2–§3/4/3 state the debt
  and deposits limits against market capitalisation only; the 30%-of-total-assets test is
  Bank Albilad's rule 505, which the result now cites (bug 6b254e277854e197ae6e8854).
  Read either key while migrating: `result.methodologies.get("total_assets_method") or
  result.methodologies.get("aaoifi_book_method")`.

- `owner_default` follows the owner's rulings of 2026-12-23 (`docs/OWNER-DECISIONS.md`) and
  verdicts change: tangible assets at least 30% (was 0.3333), deposits are cash plus
  interest-bearing securities (was cash only), and market cap is taken at the balance-sheet
  date (was the screening day). Profiles that set none of these inherit them. An input that
  cannot be read is unknown, so more stocks are `insufficient_data`.
- Local JSON files need `market_cap_date` and `interest_bearing_securities` for a verdict
  under the default rulings.

### Fixed

- Yahoo Finance no longer fills a debt, income, total assets, tangible assets or cash
  figure that SEC does not give: the result is `insufficient_data` (owner ruling
  2026-12-23, bug 6b2d9164c26db4f9790477ae). TSLA was compliant on Yahoo's debt.
- Purification amounts are rounded once from the exact figure, and up, to 4 decimal
  places. The investor amount was the per-share amount (already rounded) times the
  holding, so the error grew with the holding (1,000,000 shares: 333,300 instead of
  333,333.33), and a small positive amount could show as 0 (bug 6b24bd74b2a8db9df80a2195).

### Methodology

- Interest-bearing debt is read from a documented us-gaap tag table
  (`sharia_screener/data/balance_sheet_tags.json`, `docs/ESTIMATES.md` §4b): notes,
  convertibles, credit lines, `LongTermDebtAndCapitalLeaseObligations*` and finance leases
  are now read, each tag counted once. A structure the table cannot settle is unknown,
  never a partial sum; a filer with no debt tag reports no debt only when its liabilities
  add up without one. Every component is listed in `estimation_notes`. Verdicts can change:
  debt that was missed is now counted (feature 6b21239557747c61ea7eb65c).
- New decision point `debt_scope`: `borrowings` (default, as before: finance leases left
  out where the filing separates them) or `borrowings_and_finance_leases` (KMI, which now
  uses it).
- `deposits_scope=cash_plus_interest_bearing_securities` is supported: cash plus the
  marketable securities and short-term investments held apart from cash, at the same
  balance-sheet date. `sp_djim`, `msci`, `ftse_yasaar` and `fr_idealratings` now use it, so
  their deposits screens can fail where they passed (feature 6b20c6f4b2a8db9df80a14c0).
  `interest_bearing_only` stays unsupported:
  filings do not split cash by whether it earns interest.
- Selectable rulings: decision points with cited variants and named profiles
  (`owner_default`, `aaoifi_ss21`, `sp_djim`, `msci`, `ftse_yasaar`, `sc_malaysia`, `kmi`,
  `al_rajhi`, `albilad`, `ojk`, `fr_idealratings`, `pure_no_riba`), chosen with
  `profile=` / `rulings=` or `--profile` / `--ruling`. Sources: `docs/RULINGS.md`.
- Every result states `methodology_version`, `profile` and the variant, citations and
  any profile deviation for each decision point (feature 6b20c6f4b2a8db9df80a14c4).
- Citations name only what each source says: positions that are the owner's own
  (18-month statement age, both methods must pass, 0.3333 tangible minimum, market cap
  of the day) cite the owner's ruling alone, and every departure of a named profile from
  its source says whether it is stricter, looser or either.
- `market_cap_date` variants `statement_date`, `average_36m_month_end` (MSCI M-Series) and
  `average_24m_daily` (FTSE IdealRatings) are supported: Yahoo's split-adjusted close times
  the SEC share count moved to the same split basis; unknown, never today's figure, when
  either is missing. New profile `msci_m`. Every result has `market_cap_basis` with the
  method, value, date or window and inputs (feature 6b20786f3df7e2e2472a1c8c).
  `owner_default` uses `statement_date` (owner ruling 2026-12-23).
- New decision points `npi_denominator` (revenue, as the providers give it) and
  `npi_scope`; their other positions are unsupported.
- Non-permissible income from reported filings (feature 6b20c6f457747c61ea7eb5b4,
  docs/ESTIMATES.md §2): interest income is read as reported, reported zero or not
  reported, from interest-only tags (`InterestIncomeOther` added); tags that add
  dividends or other income are recorded as an upper bound and never used, and
  `InterestAndDividendIncomeOperating` is no longer taken as interest income. Prohibited
  segment revenue is read from the 10-K's inline XBRL instance (the old reader read
  none), one business or product axis at a time, in Decimal. Results state
  `non_permissible_income_coverage`. `owner_default` verdicts are unchanged for AAPL,
  MSFT, NVDA, KO and WMT.
- `npi_denominator=revenue_plus_interest` is supported and chosen by the `sp_djim`,
  `msci` and `fr_idealratings` profiles, whose sources divide by revenue plus interest
  income; it is unknown, not revenue alone, when interest income is.
- Custom `thresholds=` make the profile `custom` and are no longer cited as AAOIFI's.
- The deposits figure (all cash and cash equivalents) is cited to the index providers'
  scope, decision point `deposits_scope`, not to AAOIFI §3/4/3, which counts
  interest-bearing deposits only (bug 6b254e277854e197ae6e8852).
