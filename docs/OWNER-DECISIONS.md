# Decisions waiting on the owner

As of 2026-12-15. Each question is recorded under `open_questions` on its
Methodology Rule in the tracker; answer there or here and the rule record is
updated. Agents do not settle these.

## Blocking the Critical features

- [ ] **Headline basis** (rule: Interest-bearing debt ratio). Does debt over
  market cap (as §3/4/2 states) or over total assets decide the verdict, or must
  a stock pass both? Today total assets decides, so debt at 2× market cap can
  come out compliant.
- [ ] **Industry classification** (rule: Prohibited activity exclusion). Which
  industries are excluded, and is an industry missing from the table a hard
  stop? Should "financial services", "bank", "insurance" and "defense" stay
  blanket exclusions? Which words cover brewers, wineries, distilleries and
  firearms?
- [ ] **Non-permissible income** (rule: Non-permissible income ratio). When a
  filer reports no interest income, is it unknown or zero? Interest income alone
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

## Behaviour already coded, needs confirmation

- [ ] **Declared activities**: every declared prohibited activity now excludes.
  Confirm, or limit it to owner-listed activities.
- [ ] **Islamic institutions**: an allowed phrase covers only its own words, so
  a name alone no longer exempts. "Dubai Islamic Bank" with Yahoo industry
  "Banks - Regional" is now excluded. Confirm, or define how Islamic banks are
  recognised.
