# Changelog

Methodology changes are listed with the decision point (`sharia_screener/data/rulings.json`)
or tracker record they implement. Results carry `methodology_version`.

## Unreleased

### Breaking

- `methodologies.aaoifi_book_method` is renamed `methodologies.total_assets_method`, and
  `screens.<name>.method` reports the new name. AAOIFI SS 21 §3/4/2–§3/4/3 state the debt
  and deposits limits against market capitalisation only; the 30%-of-total-assets test is
  Bank Albilad's rule 505, which the result now cites (bug 6b254e277854e197ae6e8854).
  Read either key while migrating: `result.methodologies.get("total_assets_method") or
  result.methodologies.get("aaoifi_book_method")`.

### Methodology

- Selectable rulings: decision points with cited variants and named profiles
  (`owner_default`, `aaoifi_ss21`, `sp_djim`, `msci`, `ftse_yasaar`, `sc_malaysia`, `kmi`,
  `al_rajhi`, `albilad`, `ojk`, `fr_idealratings`, `pure_no_riba`), chosen with
  `profile=` / `rulings=` or `--profile` / `--ruling`. Sources: `docs/RULINGS.md`.
  `owner_default` gives the same verdicts as before.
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
  `owner_default` keeps `provider_current` while the owner's question is open.
- New decision points `npi_denominator` (revenue, as the providers give it) and
  `npi_scope`; their other positions are unsupported.
- Custom `thresholds=` make the profile `custom` and are no longer cited as AAOIFI's.
- The deposits figure (all cash and cash equivalents) is cited to the index providers'
  scope, decision point `deposits_scope`, not to AAOIFI §3/4/3, which counts
  interest-bearing deposits only (bug 6b254e277854e197ae6e8852).
