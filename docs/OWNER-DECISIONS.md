# Decisions waiting on the owner

As of 2026-12-17. Each question is recorded under `open_questions` on its
Methodology Rule in the tracker; answer there or here and the rule record is
updated. Agents do not settle these.

## Blocking the Critical features

- [ ] **Headline basis** (rule: Interest-bearing debt ratio). Does debt over
  market cap (as §3/4/2 states) or over total assets decide the verdict, or must
  a stock pass both? Today total assets decides, so debt at 2× market cap can
  come out compliant.
- [ ] **Industry classification** (rule: Prohibited activity exclusion). Which
  industries are excluded (sign-off of `docs/INDUSTRY-TABLE-REVIEW.md`)? Should "financial services", "bank", "insurance" and "defense" stay
  blanket exclusions? Which words cover brewers, wineries, distilleries and
  firearms?
- [ ] **Non-permissible income** (rule: Non-permissible income ratio). Interest income alone
  is a lower bound: may it support a compliant verdict and a purification
  amount? Do dividends count? Is total income revenue only?

## Other inputs and limits

- [ ] **Statement age** (rule: Data reference period): the maximum age of a
  filing before a screen is insufficient data.
- [ ] **Debt** (rule: Interest-bearing debt ratio): do convertible notes, notes
  payable, credit lines and finance leases count?
- [ ] **Deposits** (rule: Interest-bearing deposits ratio): do marketable debt
  securities and term deposits count, and is all cash interest-bearing?
- [ ] **Tangible assets** (rule: Tangible assets composition): one third or 30%
  (check against the standard's text), whether receivables count, and whether
  0.3333 or exactly 1/3 is the limit.
- [ ] **Limits**: confirm a ratio exactly at a limit passes, for all four screens.
- [ ] **Estimates** (rule: Missing data is a hard stop): may an estimate that
  can only make the verdict stricter be used by default?
- [ ] **Purification** (rule: Purification amount): compute it when only the
  market-cap method passes? Pro-rate by holding period or by dividends received?
- [ ] **Market-cap date** (rule: Data reference period): take market cap at the
  statement date rather than today?

## Decided

- [x] **No interest income reported** (2026-12-17, rule: Non-permissible income
  ratio). It is unknown, not zero. Every result built on it (the ratio, the
  verdict, purification) carries that unknown and says so.
- [x] **No industry found** (2026-12-17, rule: Prohibited activity exclusion). A
  stock with no industry never passes the sector screen. Use every reliable
  source to find one before giving up.
- [x] **Dual-class share counts** (2026-12-17, rule: Purification amount). Support
  both: equal weight (every share counts once, classes summed) and normalized
  (each class weighted by its economic rights, e.g. Berkshire B = 1/1500 of A).
- [x] **Industry not in the table, or mixed** (2026-12-17, rule: Prohibited
  activity exclusion). Both are a hard stop: `insufficient_data`
  (`industry_unknown`) until the table or a revenue check settles them. This
  covers a label the table doesn't know and a mixed SIC code such as 7011.
- [x] **Purification with unknown income** (2026-12-17, rule: Purification
  amount). No amount and no lower bound; status `unknown` with the reason.
- [x] **Known part over 5%** (2026-12-17, rule: Non-permissible income ratio).
  Prohibited segment revenue alone over 5% of total income fails the screen even
  when interest income is unknown.
- [x] **Library default** (2026-12-17). `fail_on_insufficient_data=True` stays the
  default and raises on every `insufficient_data` outcome.
- [x] **Dual-class details** (2026-12-17, rule: Purification amount). Equal
  weight is the headline wash per share; normalized is reported beside it. Class
  weights live in the hand-kept, cited `sharia_screener/data/share_classes.json`,
  and a company not in it gets normalized `unknown`. Equal dividend rights are
  enough for weight 1 (GHC). When no complete SEC count exists, Yahoo's count is
  used as an estimate, flagged in `estimation_notes`.

## Behaviour already coded, needs confirmation

- [ ] **Declared activities**: every declared prohibited activity now excludes.
  Confirm, or limit it to owner-listed activities.
- [ ] **Islamic institutions**: an allowed phrase covers only its own words, so
  a name alone no longer exempts. "Dubai Islamic Bank" with Yahoo industry
  "Banks - Regional" is now excluded. Confirm, or define how Islamic banks are
  recognised.
