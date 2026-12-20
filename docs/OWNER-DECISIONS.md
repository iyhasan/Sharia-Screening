# Decisions waiting on the owner

As of 2026-12-17. Each question is recorded under `open_questions` on its
Methodology Rule in the tracker; answer there or here and the rule record is
updated. Agents do not settle these.

## Blocking the Critical features

- [ ] **Industry classification** (rule: Prohibited activity exclusion). Which
  industries are excluded (sign-off of `docs/INDUSTRY-TABLE-REVIEW.md`)? Should
  "financial services", "bank" and "insurance" stay blanket exclusions?
- [ ] **Non-permissible income** (rule: Non-permissible income ratio). Interest income alone
  is a lower bound: may it support a compliant verdict and a purification
  amount? Do dividends count? Is total income revenue only?
  Added 2026-12-20 (docs/ESTIMATES.md §2): may a tag for interest plus
  dividends or other income (an upper bound), or MSFT's `InvestmentIncomeNet`,
  fail a stock when no interest-only tag is reported (today it is named, never
  used)? Is "complete" coverage, which sees only prohibited activities that are
  their own segment, enough for a compliant verdict? A segment named "X and other"
  is not counted: confirm.

## Other inputs and limits

- [ ] **Debt** (rule: Interest-bearing debt ratio): do convertible notes, notes
  payable, credit lines and finance leases count? Coded 2026-12-20: notes,
  convertibles (any coupon) and drawn credit lines count; finance leases are the
  ruling `debt_scope`, left out by default as before (KMI counts them). Also: may
  a total that holds finance leases with no lease figure to subtract be counted
  whole (stricter), as now? Tag table: `docs/ESTIMATES.md` §4b.
- [ ] **Deposits** (rule: Interest-bearing deposits ratio): do marketable debt
  securities and term deposits count, and is all cash interest-bearing? Coded
  2026-12-20: securities beside cash can now be read
  (`deposits_scope=cash_plus_interest_bearing_securities`, used by the index
  profiles); `owner_default` keeps cash and cash equivalents until you decide.
  AAOIFI's interest-bearing-only scope stays unsupported, as filings do not split
  cash by whether it earns interest.
- [ ] **Tangible assets minimum** (rule: Tangible assets composition): one third
  or 30%, and 0.3333 or exactly 1/3? An agent is finding the standard's text to
  report back with the citation; 0.3333 stays meanwhile.
- [ ] **Estimates** (rule: Missing data is a hard stop): may an estimate that
  can only make the verdict stricter be used by default?
- [ ] **Purification** (rule: Purification amount): pro-rate by holding period
  or by dividends received?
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
- [x] **Headline basis** (2026-12-17, rule: Interest-bearing debt ratio). A
  stock must pass both the market-cap and the total-assets method.
- [x] **Statement age** (2026-12-17, rule: Data reference period). At most 18
  months; older is `insufficient_data` (`stale_financials`).
- [x] **Limits** (2026-12-17). A ratio exactly at a limit passes.
- [x] **Tangible assets composition** (2026-12-17). Real assets only: PP&E,
  inventory, right-of-use and other physical assets. Cash and receivables don't
  count, and net tangible assets is never used.
- [x] **Sector coverage** (2026-12-17, rule: Prohibited activity exclusion).
  Exclude alcohol producers, interest-based lenders and card networks. Weapons
  are not prohibited in themselves: only companies on a hand-kept, cited list
  (products contributing to genocide and similar) are excluded; other weapons
  and defense companies screen on their ratios with a `weapons_review` flag.
  Coded 2026-12-17; the proposed list to sign off is in
  `docs/EXCLUDED-COMPANIES-REVIEW.md`, table changes in `docs/INDUSTRY-TABLE-REVIEW.md`.

## Behaviour already coded, needs confirmation

- [ ] **Declared activities**: every declared prohibited activity now excludes.
  Confirm, or limit it to owner-listed activities.
- [ ] **Islamic institutions**: an allowed phrase covers only its own words, so
  a name alone no longer exempts. "Dubai Islamic Bank" with Yahoo industry
  "Banks - Regional" is now excluded. Confirm, or define how Islamic banks are
  recognised.
