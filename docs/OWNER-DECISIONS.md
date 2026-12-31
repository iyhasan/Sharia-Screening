# Decisions waiting on the owner

As of 2026-12-23. Each question is recorded under `open_questions` on its
Methodology Rule in the tracker; answer there or here and the rule record is
updated. Agents do not settle these.

## Blocking the Critical features

- [ ] **Industry classification** (rule: Prohibited activity exclusion). Which
  industries are excluded (sign-off of `docs/INDUSTRY-TABLE-REVIEW.md`)? Should
  "financial services", "bank" and "insurance" stay blanket exclusions?
- [ ] **Non-permissible income** (rule: Non-permissible income ratio). Interest income alone
  is a lower bound: may it support a compliant verdict and a purification
  amount? Do dividends count? Is total income revenue only?
  Added 2026-12-20 (docs/ESTIMATES.md §2): is "complete" coverage, which sees only
  prohibited activities that are their own segment, enough for a compliant verdict? A segment named "X and other"
  is not counted: confirm.

## Decided

- [x] **Companies excluded by name** (2026-12-31, rule: Prohibited activity exclusion). The seven
  leave the package and are kept by TickerSafi; a caller names its own in company reviews.
- [x] **Lenient set: patents, brands, licenses and software count as assets, goodwill does not**
  (2026-12-31, rule: Tangible assets composition). The owner's choice, not a scholar's ruling.
- [x] **Interest income estimated from Federal Reserve rates** (2026-12-31, rules: Missing data is a
  hard stop; Non-permissible income ratio; Purification amount). "estimates are fine for strict as
  long as the estimates are on the conservative side". Doubled by default, as it is in the lenient
  set; the amount to give away always doubled; always marked as an estimate. This replaces, for
  interest income only, the 2026-12-23 ruling that no estimate decides a screen (docs/ESTIMATES.md
  section 10).

- [x] **When scholars leave a question open** (2026-12-31, all rules). The owner: "For any
  rulings lean on what scholars say, and try to be more conservative when there's no absolute
  concrete ruling to what you think is religiously safer". Such a choice is recorded here as
  this project's precaution, never as a scholar's ruling.
- [x] **Kept at the stricter reading** (2026-12-31, applying the line above). Sources differ
  on these and the stricter default stays; the others remain selectable or recorded.
  - Tangible assets minimum: 30% (SS 21 3/19), though SS 59 8/1 and IIFA Resolutions 188 and
    226 set none for an operating company.
  - What counts as tangible: physical assets only, though SS 21 3/19 adds "benefits and rights".
  - Both bases must pass, all cash counts as deposits, and statements are at most 18 months old.
  - Declared activities: every declared prohibited activity excludes.
- [x] **One failed check decides** (2026-12-31, applying the line above; rule: Missing data is
  a hard stop). A stock that fails a check on filed figures is `non_compliant` even when
  another required figure is missing. AAOIFI SS 21 3/4 sets the conditions together, and
  3/4/8 requires giving up the investment when they cannot be applied; MSCI §2 treats
  insufficient information as non-compliant. No missing figure could make it pass. Stale
  statements still give `insufficient_data`.
- [ ] **To verify for 0.5.0, both on the safer side** (2026-12-31).
  - One failed check decides while the business is unknown too, for the same reason: no finding
    about the business could make the stock pass.
  - An approved "partly prohibited" company needs cited sales figures before it can pass. Without
    them Walmart and Amazon would pass with no alcohol, pork or film sales counted. A project
    precaution, not a scholar's ruling.
- [ ] **Lenient rules, to verify for 0.5.0** (2026-12-31, `owner_lenient`, docs/ESTIMATES.md
  section 9). The owner: "estimate out of strict, used in lenient", and "I agree with leaving
  goodwill out but check with scholars first". No source was found that says outright whether
  patents, software or goodwill count toward the 30% minimum. The default does not change.
- [x] **Finance leases** (2026-12-31, rule: Interest-bearing debt ratio). They count as debt.
  The owner: "Then we count them", on the advice that KMI counts them, no other source read
  names them, and counting is stricter. An IFRS filer has one kind of lease, so all its lease
  liabilities count. `borrowings` stays selectable, and the profiles that follow a source which
  does not name leases keep it. It replaces the 2026-12-23 ruling below.
- [x] **Companies without an annual report** (2026-12-31, rule: Data reference period). Read
  income from the latest 10-Q for the year so far, at least six months, and never scale it up
  to a year. Purification is then for those months only. The annual report is used once filed.
  Coded as `income_period` (docs/ESTIMATES.md section 4); `annual_only` keeps the old behaviour,
  which left the income unknown.
- [x] **Unclear figures** (2026-12-30, rule: Missing data is a hard stop). When a figure is
  unclear in the filing but provably lies within a range, run the check at both ends. The
  worst case passes: pass. The best case fails: fail. Anything between: unknown. It covers
  debt, deposits, non-permissible income and tangible assets (whose worst case is the low
  end). Both ends must come from filed figures. Coded as `unclear_figures`
  (docs/ESTIMATES.md section 6); `stay_unknown` keeps the old hard stop. It replaces the
  2026-12-23 "Interest reported only with other income" where the filing shows the wider
  line holds all interest income; MSFT's still does not qualify.
- [x] **Official sources only** (2026-12-31). Figures come from the body that publishes them.
  Yahoo Finance is removed (`docs/PRICE-SOURCES.md`).
- [x] **Industry names** (2026-12-31, rule: Prohibited activity exclusion). The SEC's codes for
  now; our own categories later. Where a code is too broad the industry is unknown. Readings of single
  companies belong to the application, not the package (`docs/COMPANY-REVIEWS.md`).
- [x] **Labor Department codes** (2026-12-31, rule: Prohibited activity exclusion). The code an
  employer gives on Form 5500 can exclude or flag a company, never clear it
  (`docs/INDUSTRY-SOURCES.md`).
- [x] **Package name** (2026-12-31). It stays `sharia-screener`.
- [x] **Tangible assets minimum** (2026-12-23, rule: Tangible assets composition).
  30% of total assets, SS 21 cl. 3/19. It was 0.3333.
- [x] **Finance leases** (2026-12-23, replaced 2026-12-31, rule: Interest-bearing debt ratio). Not debt:
  paying to use an asset is not a loan. A total that cannot be split from its leases
  is still counted whole. KMI's reading stays selectable (`debt_scope`).
- [x] **Zero-coupon convertibles** (2026-12-23, rule: Interest-bearing debt ratio). A
  0% note issued at full value is not interest-bearing, but is left out only when the
  filing shows both; discounted or unclear notes count. IIFA Resolution 60 (11/6),
  clause 2 (https://iifa-aifi.org/en/32428.html) forbids zero-coupon bonds for their
  discount; it does not mention convertibles, so the full-value case is an inference.
  Not coded yet: all convertibles count until it is.
- [x] **Deposits** (2026-12-23, rule: Interest-bearing deposits ratio). All cash plus
  interest-bearing securities and short-term investments, as the index providers count.
- [x] **Market-cap date** (2026-12-23, rule: Data reference period). The balance-sheet
  date. A share class that does not trade is valued at the traded class's price, scaled
  by its economic rights.
- [x] **Interest reported only with other income** (2026-12-23, rule: Non-permissible
  income ratio). Stays unknown; an upper bound such as MSFT's is named, never used.
- [x] **Estimates** (2026-12-23, replaced for interest income on 2026-12-31, rule: Missing data is a hard stop). No estimate decides
  a screen, not even a stricter one: the result stays `insufficient_data`.
- [x] **Purification timing** (2026-12-23, rule: Purification amount). Offer both. The
  holder at the period end owes the full amount (SS 21 3/4/6/1, the default); by days
  held is an option, labelled as having no primary source. The option is not coded yet.
- [x] **Purification rounding** (2026-12-23, rule: Purification amount). Always up.
- [x] **Weapons list** (2026-12-23, rule: Prohibited activity exclusion). Lockheed
  Martin, Elbit Systems, Boeing and Caterpillar approved.
- [x] **Islamic banks** (2026-12-23, rule: Prohibited activity exclusion). Exempt from
  the bank exclusion only when on a hand-kept, cited list showing a Shariah board over
  all activities. Not coded yet: none is exempt until the list exists.
- [x] **Methodology version** (2026-12-23). `aaoifi-ss21+owner-<date of last ruling>`.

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
  enough for weight 1 (GHC). When no complete SEC count exists, the count is
  unknown.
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
  Coded 2026-12-17; the company list moved to TickerSafi on 2026-12-31. Table changes in `docs/INDUSTRY-TABLE-REVIEW.md`.
