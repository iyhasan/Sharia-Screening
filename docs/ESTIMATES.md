# Estimation Notes (Unified Provider)

The **unified provider** uses SEC filings, SEC-published prices and Federal Reserve exchange rates (`docs/PRICE-SOURCES.md`). Some required fields are not explicitly reported in public filings, so we apply transparent, documented heuristics. These estimates are always flagged in the output under `estimation_notes`.

## 1) Interest‑bearing deposits
**Goal:** The deposits figure for the deposits screen, in the scope the `deposits_scope` ruling chooses (`docs/RULINGS.md` §4).

**Components, all read at the one balance‑sheet date of section 4** (tags in `sharia_screener/data/balance_sheet_tags.json`, `deposits`):

| Component | Tags | Notes |
|---|---|---|
| Cash | `CashAndCashEquivalentsAtCarryingValue` (SEC only; see §5) | demand deposits, money‑market funds, Treasury bills and commercial paper within three months |
| Current securities and deposits | `CashCashEquivalentsAndShortTermInvestments` less cash, else the balance‑sheet lines `MarketableSecuritiesCurrent`, `ShortTermInvestments`, `OtherShortTermInvestments`, `DebtSecuritiesCurrent`; only when none is tagged, the note figures `AvailableForSaleSecuritiesDebtSecuritiesCurrent`, `HeldToMaturitySecuritiesCurrent`, `TimeDepositsAtCarryingValue`, `CertificatesOfDepositAtCarryingValue` | time deposits are usually inside short‑term investments, so they are read only when no line is tagged |
| Non‑current securities | the lines `MarketableSecuritiesNoncurrent`, `DebtSecuritiesNoncurrent`; else the note figures `AvailableForSaleSecuritiesDebtSecuritiesNoncurrent`, `HeldToMaturitySecuritiesNoncurrent` | |

Chevron and Target give cash only under another tag (`cvx:CashAndCashEquivalentsExcludingTimeDeposits`; `CashCashEquivalentsAndShortTermInvestments` on a line shown as "Cash and cash equivalents"). Both are listed in `sharia_screener/data/filed_figures.json` and must agree with the cash‑flow statement's cash total in the same filing.

**By scope:**
- `cash_and_equivalents`: cash only, flagged in `estimation_notes`. The `owner_default` until 2026-12-23.
- `cash_plus_interest_bearing_securities` (`sp_djim`, `msci`, `ftse_yasaar`, `fr_idealratings`): cash + current + non‑current securities. Each part is listed in `estimation_notes`.
- `interest_bearing_only` (AAOIFI SS 21 §3/4/3, SC Malaysia, KMI, Albilad): **unsupported**. Filings do not split cash by whether it earns interest: demand deposits are not tagged as interest‑bearing or not, and cash equivalents mix money‑market funds, Treasury bills and commercial paper with other balances. A figure for it would be a guess.

**Rules:**
- **Note totals are never added to cash.** `AvailableForSaleSecuritiesDebtSecurities` and its maturity breakdowns also hold the securities a filer counts in cash equivalents (NVDA 2026‑10‑25: 36,200m of AFS debt securities against 24,423m on the marketable‑securities line). They are read only when the filer tags no balance‑sheet investment line, with a note that they may overstate.
- Two current (or non‑current) tags that give different figures, neither the sum of the others, make the securities **unknown** (BA tags `ShortTermInvestments` 11,216m and `OtherShortTermInvestments` 10,660m). So does a cash‑and‑short‑term subtotal that cannot hold the lines tagged.
- `LongTermInvestments`, `OtherLongTermInvestments`, `Investments` or the undivided `MarketableSecurities`, with no non‑current securities line beside them: the securities are **unknown**, within the range of section 6. These lines mix equity stakes with debt securities and the filing does not separate them (MSFT's `LongTermInvestments` 37,808m). With a securities line beside them, they are named as not counted.
- No investment tag at the date: securities **counted as none**, with a note (most companies hold none).
- Marketable securities and short‑term investments can hold equity securities, which earn no interest. They are counted, which can only make the screen stricter; a note says so.
- Securities are added only to an SEC cash figure of the same date.
- Unknown securities make the deposits screen `unknown` under the wider scope, never a cash‑only pass.
- If no cash figure is available, deposits are **unknown** under every scope: the screen is `unknown` and named in `unknown_inputs`. They are never assumed to be 0.

**Decided (owner, 2026-12-23):** `owner_default` counts all cash plus securities (`cash_plus_interest_bearing_securities`).

## 2) Non‑permissible income
**Goal:** Measure non‑permissible income for the 5% screen and purification from what the annual filing reports, and say how much of it was measured.

**Non‑permissible income = interest income + prohibited segment revenue**, both for the annual period of revenue (section 4). Under every supported `npi_scope` (owner default `interest_and_prohibited_revenue`) dividend income is outside it, so a figure that includes dividends is never used as interest income.

### Interest income (SEC companyfacts, us‑gaap, revenue's annual period)

| Kind | Tags | Used as |
|---|---|---|
| Interest only | `InvestmentIncomeInterest` (interest on non‑operating securities), `InterestIncomeOther` (interest "classified as other"; Alphabet's whole interest line), `InterestIncomeOperating` (operating interest) | the figure. If more than one is reported, the largest stands alone and the others are named in `estimation_notes`; they are never added, as they may overlap. |
| Interest plus something else | `InvestmentIncomeInterestAndDividend`, `InterestAndDividendIncomeOperating` (interest and dividends), `InterestAndOtherIncome` (interest and other income) | an **upper bound** only: never below interest income, never the figure. |
| | `InvestmentIncomeNet` (interest and dividends net of investment expense; Microsoft's "interest and dividends income" line) | **roughly** an upper bound: investment expense could take it below interest income. |
| Not read | `NonoperatingIncomeExpense`, `OtherNonoperatingIncomeExpense`, `InterestIncomeExpenseNet`, `InterestIncomeExpenseNonoperatingNet` | net of interest expense, losses and other items, so not even an upper bound: Apple's FY2026 `NonoperatingIncomeExpense` is $1,174m, while its last tagged interest and dividend income (FY2023) was $3,750m. |

Three cases are kept apart and recorded in `estimation_notes` and the unknown reason:
- **Reported:** an interest‑only tag for the period. Note: `non_permissible_income includes SEC-reported interest income (<tag>, FY <start> to <end>)`.
- **Reported zero:** an interest‑only tag of 0, or a strict upper‑bound tag of 0 (interest plus something non‑negative is 0, so interest is 0). Non‑permissible income is then a figure, 0 plus any prohibited segment revenue.
- **Not reported:** no interest‑only tag for the period. Interest income is **unknown, not 0** (owner ruling 2026‑12‑17), so non‑permissible income is unknown: the 5% screen is `unknown`, the verdict cannot be `compliant` and no purification amount is given. An upper bound, if tagged, is named in the reason (`InvestmentIncomeNet 3301000000 is roughly an upper bound (net of investment expense) only and is not used`) and is never the figure. It gives a range only when the filing shows it holds all interest income, before losses and expense (section 6). A tag of another period is never read.

**Two bound tags are added, not compared.** Each can be a separate income line (VTR 2025: $22.6m of interest on its loans under `InterestAndDividendIncomeOperating`, $21.0m under `InterestAndOtherIncome`), so only their sum is never below all interest income, and interest is 0 only when every one of them is 0. The same amount under two tags is one line tagged twice.

**From the filing itself.** When companyfacts gives no interest‑only figure, the 10‑K for the same annual period is read (`filing_gaps.py`):
- `InterestAndOtherIncome` is the figure, not a bound, when every label the filer shows for it in that filing is exactly "Interest income" (IDXX, FAST). Costco's "Interest income and other, net" stays a bound. Labels are compared whole, and only for this standard tag.
- `sharia_screener/data/filed_figures.json` lists, by hand and with the words of the note, figures tagged with a dimension: Chevron's $257m is on its "All Other" segment, and the note says investment interest income is managed there for the whole company. A segment's or component's figure without such a statement is never the total. Where only a ceiling can be shown it is an upper bound: Cummins (segments' interest income plus investees' "royalty and interest income"), Monolithic Power (interest, discount amortization and other), Microsoft (interest and dividends). These entries are used only for the filing they were read in; a newer 10‑K must be read before they apply again.
- Interest income stated only in the MD&A text (COST, COR, COHR) has no tag and is not read. FERG, DAL, CAH, GWW, TGT, FCX, CEG and VLO give only net interest expense or a net "other" line: unknown.

As recorded: NVDA, KO, WMT and GHC report `InvestmentIncomeInterest`, GOOGL `InterestIncomeOther`; MSFT reports only `InvestmentIncomeNet` and AAPL no interest tag at all (it stopped tagging `InvestmentIncomeInterestAndDividend` after FY2023), so both stay `insufficient_data` on this screen.

### Prohibited segment revenue (the latest 10‑K's XBRL instance)

- **Source:** the latest annual filing's own XBRL instance (SEC's extracted `<primary>_htm.xml` for an inline XBRL 10‑K; `SecFilingSource`, section 4), read only when its report date is the end of revenue's annual period. companyfacts cannot be used: it drops every dimensioned fact.
- **Facts read:** revenue (`Revenues`, `SalesRevenueNet`, `RevenueFromContractWithCustomerExcludingAssessedTax`, `...IncludingAssessedTax`) for that fiscal year whose one dimension is a business segment axis (`StatementBusinessSegmentsAxis`) or a product axis (`srt:`/`us-gaap:ProductOrServiceAxis`), optionally beside `ConsolidationItemsAxis = OperatingSegmentsMember` (a segment total before eliminations). A fact with any other dimension (country, product within segment, customer) is not read, so a split is never added to another. A member reported under several revenue tags, or before and after eliminations, keeps the largest. All amounts are `Decimal`.
- **Matching:** each member name is split into words (`brka:BerkshireHathawayInsuranceGroupMember` → "Berkshire Hathaway Insurance Group") and matched, whole words only, against the prohibited keywords (`segment_rules`, else the screening list); an allowed phrase exempts the member. Words after "excluding", "except", "without" or "other than" are not matched: Snap-on's "Product And Services Excluding Financial Services" is not financial services. A member that names a prohibited activity together with "other" (Berkshire's "Insurance And Other", which also holds manufacturing and retail) is **not counted**: it cannot be split, and counting it whole would overstate.
- **Per axis:** if the axis's members add up exactly to a total revenue figure, the prohibited members are summed; otherwise members may nest (Apple's `ProductMember` holds `IPhoneMember`), so only the largest prohibited member counts.
- **What is left out:** a member not counted for either reason is still in the **most** the prohibited revenue can be: on the axis where it is largest, the sum of every matched member, bundled ones included. With interest income reported, non-permissible income is then a range (interest plus the counted part, to interest plus the most). The check passes only if the top is within the limit, and purification is stated as a maximum.
- **Across axes:** never added. Each axis splits the same revenue, so the largest prohibited amount found on one axis stands. A business‑segment axis can be geographic (Apple's and Coca‑Cola's segments are regions); that is harmless, as no region matches a keyword and it is never added to the product axis.
- **Notes:** which filing and axes were read and the prohibited members found (`segment revenue read from SEC 10-K <accession> (<axes>); prohibited: none`), or why none was read (no filing for the income period, no segment revenue, filing unreadable).

With interest income unknown, prohibited segment revenue is the **known part** (`non_permissible_income_floor`): over 5% of total income alone, it fails the screen (owner ruling 2026‑12‑17, Known part over 5%); otherwise the screen stays `unknown` and the reason quotes the amount. Berkshire (recorded): its insurance group segment, $104,212m, is the known part.

### Coverage

`non_permissible_income_coverage` on `Financials` and on the result says how much was measured:
- `complete`: interest income reported (or 0) and segment revenue read, every prohibited member counted. This is complete **only as far as the filing's segments show**: a prohibited line inside a wider segment (alcohol in a grocer's grocery sales) is never seen.
- `lower_bound`: interest income reported, but no segment revenue was read, or a prohibited member was bundled ("and other") or left out of a nesting axis (then the figure is a range, see What is left out).
- `unknown`: interest income not reported.

Whether a `lower_bound` (or `complete` in the sense above) may support a compliant verdict and a purification amount is an open owner question (docs/OWNER-DECISIONS.md, Non‑permissible income); today a `complete` figure does, a `lower_bound` with no segment revenue read does, and one with prohibited members left out does only through its range.

### Income denominator (`npi_denominator`)

- `revenue` (owner default): revenue, as `total_income`.
- `revenue_plus_interest` (S&P/DJIM, MSCI, FR IdealRatings profiles): revenue plus the interest income above, when it is outside revenue. It is unknown, and so is the screen, when interest income is not reported, when it is operating interest (`InterestIncomeOperating`, which revenue may already hold). Revenue alone is never used in its place: it would be a smaller denominator than the source's. The result notes `total_income = revenue <r> + interest income <i>`.
- `total_income` (revenue plus other income) stays unsupported: other income is tagged only net of other expenses and losses.

**Rationale:** Interest income and segment revenue are what a 10‑K reports; anything else would be a guess. A keyword guess from the business summary (formerly 5% on a match, else 0%) put an unmeasured figure exactly on, or far under, the 5% threshold, so it decided the screen and the wash amount without data.

## 3) Tangible assets
**Goal:** Determine tangible assets for the asset‑composition screen (minimum 30% of total assets; see AAOIFI SS 21 clause 3/19 below).

**Owner ruling (2026‑12‑17):** tangible assets are **real assets only**: PP&E, inventory, right‑of‑use and other physical assets. Cash, receivables, securities, goodwill, intangibles and deferred tax never count. "Net tangible assets" (equity minus intangibles, net of liabilities) is never used: SEC `NetTangibleAssets` is not read.

**SEC (us‑gaap tags, read at the one balance‑sheet date of section 4):**

| Component | Tags | Meaning |
|---|---|---|
| Property (required) | `PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization` | PP&E plus finance‑lease ROU assets, net of depreciation, as one figure |
| | `PropertyPlantAndEquipmentNet` | PP&E net of depreciation (may or may not include finance‑lease ROU) |
| | `PublicUtilitiesPropertyPlantAndEquipmentNet` | utility plant, net |
| | `FinanceLeaseRightOfUseAsset` | finance‑lease ROU assets, net |
| | `RealEstateInvestmentPropertyNet` | real estate held for investment (REITs), net |
| | `OilAndGasPropertyFullCostMethodNet`, `OilAndGasPropertySuccessfulEffortMethodNet` | oil and gas properties, net |
| | `MineralPropertiesNet` | mineral properties, net |
| | `PropertyPlantAndEquipmentExcludingLessorAssetUnderOperatingLeaseAfterAccumulatedDepreciation` | PP&E net, without equipment leased out to customers (GM) |
| Inventory | `InventoryNet`, else `InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings` | inventory net of reserves (the second, used by GHC, is also net of customer advances) |
| | `InventoryRealEstate`, `InventoryOperativeBuilders` | homebuilders' land and houses for sale, as one total; the largest inventory figure counts, never a sum |
| Operating‑lease ROU | `OperatingLeaseRightOfUseAsset` | operating‑lease right‑of‑use assets |

**Property on a line of the filer's own.** Some balance sheets give property only under the filer's own tag or split by a dimension, which companyfacts drops. `sharia_screener/data/filed_figures.json` lists them by hand; the figure is read from the 10‑K or 10‑Q of the balance‑sheet date and used only while the identities listed with it hold in that filing:

| Filer | Property |
|---|---|
| GE, GEV | the property line less the operating‑lease ROU it holds (= `PropertyPlantAndEquipmentGross` less accumulated depreciation) |
| AEP | the parent's total property, plant and equipment, net |
| URI | rental equipment, net + property and equipment, net (two lines, one tag, split by asset type) |
| VTR | net real estate property less acquired lease intangibles (not physical) and less the operating leases it holds |

Gross PP&E less accumulated depreciation is not used as a general rule: of 3,087 filers at 2025‑12‑31 that also tag net PP&E, 87 would come out too high. ABNB's 10‑Q gives no property figure at all, so it stays unknown.

**Rules:**
- **Property counts the largest reported property tag once, never their sum.** The tags can overlap: Apple's `PropertyPlantAndEquipmentNet` already includes its finance‑lease ROU (also tagged `FinanceLeaseRightOfUseAsset`), while Walmart reports it as a separate line, and companyfacts cannot say which. Taking the largest never double‑counts. When the parts are separate it understates, which can only fail a company, never pass it. Every tag left out is named in `estimation_notes`.
- **Tangible assets = property + inventory + operating‑lease ROU.** These are separate balance‑sheet lines (current inventory, non‑current PP&E). The operating‑lease ROU asset is assumed not to be inside PP&E. ASC 842 lets a filer put it in another line and only disclose which line (an XBRL extensible‑list fact that companyfacts does not carry), so this is an open question on the rule.
- **Missing data:**
  - No property tag at the balance‑sheet date: tangible assets are **unknown**. Every operating company has some PP&E, so a missing tag means a tag the screener does not read, not zero.
  - No inventory or no operating‑lease ROU tag at that date: **counted as none**, with a note (`no inventory reported, counted as none`). A software company has no inventory line and a company without leases has no ROU line. Counting them as none can only understate tangible assets. This is a judgement call, recorded as an open question on the "Tangible assets composition" rule.
  - Parts of a homebuilder's inventory without a total (`InventoryHomesUnderConstruction`, `InventoryLandHeldForSale` and the like): **unknown**, not none, and checked as a range (section 6).
  - A component reported at that date with conflicting values is **unknown**, not none.
- Biological assets and timber have no general us‑gaap tag here; filers under IFRS (20‑F) are not covered by this tag set.

No tangible assets figure from SEC means unknown (section 5).

**AAOIFI text:** SS 21 clause 3/19 (trading in shares of a company whose assets mix tangible assets, benefits, cash and debts) requires the market value of tangible assets, benefits and rights to be "not be less than 30% of the total assets value". The footnote to clause 3/1 and the Shari'ah basis (Appendix (b), item 18) say one third. The screener keeps 0.3333 of total assets at book value until the owner decides (open question on the rule). SS 59 (Sale of Debt, 2018) clause 8/1, read in an SBP-annotated copy, appears to lift the minimum for operating companies; this is not applied.

## 4) SEC periods and tag precedence
**Goal:** Every ratio input comes from one consistent filing period, and no amount is counted twice.

**Periods:**
- **Income items** (revenue, interest income) come from the latest **annual** entry: a 10-K (or 10-K/A, 10-KT) fact with `fp = FY` and a 350–380 day duration. Interest income must cover exactly the same period as revenue. Foreign companies: section 7.
  - **No annual report yet** (owner ruling 2026-12-31, `income_period=year_to_date`): the actual year to date of the latest 10-Q, from 175 days (about six months), with interest and segment revenue for exactly that period. It is never scaled up. The share count then comes from the 10-Q's cover. A company with any annual report on file is never read this way.
  - **A successor registrant** (XOM since 2026-07-01, ExxonMobil Holdings Corp) has only 10-Qs under its own CIK; the 10-Ks are its predecessor's. `sharia_screener/data/predecessors.json` links the two by hand, each link citing the successor's own filing under Rule 12g-3, never by name. The predecessor's facts filed before the reorganisation are read until the successor files its own 10-K, and only when the successor's filing repeats the same total assets for the predecessor's last fiscal year end; otherwise they are not used and a note says so. A spin-off (HONA) has no link: its former parent's income is not its own.
  - **Revenue tags**, the latest period first, then in this order: `Revenues`, `RegulatedAndUnregulatedOperatingRevenue` (a utility's total, e.g. DUK and XEL), `SalesRevenueNet`, `RevenueFromContractWithCustomerExcludingAssessedTax`, `RevenueFromContractWithCustomerIncludingAssessedTax` (the revenue line of CRWD, VLO and TJX). A contract-revenue tag can be only part of revenue (HUM's services, DUK's contracts), so it is read only when no total is tagged for the period.
- **Balance-sheet items** (assets, debt, cash, tangible-asset components) are instants, all read at **one date**: the latest `Assets` instant on or after the annual period's end, or `LiabilitiesAndStockholdersEquity` (the same figure, from the other side of the balance sheet) when `Assets` is not reported (SEIC). A tag not reported at that date is treated as missing; an older value is never used.
- **Shares outstanding** come from the `dei` cover-page fact `EntityCommonStockSharesOutstanding`. The provider always reads the **latest annual filing's own XBRL instance** (`SecFilingSource`), because companyfacts drops every dimensioned fact and so cannot tell a one-class count from an all-class one.
  - **Which filing:** the newest 10-K, 10-KT or a full amendment. A 10-K/A without a cover count and balance-sheet figures at its report date (typically Part III only) is skipped for the original.
  - **One undimensioned cover count, nothing per class:** that is the count. The companyfacts value (the same fact, dated on or after the balance-sheet date, possibly from a later 10-Q) is used if present, else the filing's.
  - **Per-class cover counts** (GHC, GOOGL, META, BRK): summed over every class, e.g. GHC `CommonClassA 964001 + CommonClassB 3397834 = 4361835`. The note names the form, accession, date and each class. The sum is used only when it is complete: every class with a per-class `CommonStockSharesOutstanding` on the latest balance sheet has a cover count (balance-sheet facts on another axis, such as Meta's equity-statement `StatementEquityComponentsAxis`, are not classes; where the balance sheet also gives an undimensioned total, the classes must add up to it); all counts share one date, carry no other dimension and agree when repeated; an undimensioned cover count beside them must equal their sum (a filer may tag one class without a dimension). Otherwise there is no SEC figure (never a partial sum), the companyfacts value is not used either, and the count is unknown with the reason.
    A class with 0 shares on the balance sheet is left out (BWA), and a single class may differ from the total by the total's own rounding (IP).
  - **One named class, no class on the balance sheet** (CNK): when the cover count is within 0.1% of the balance sheet's one total, that class is all the shares, and it needs no weight.
  - **Subsidiaries on the same cover** (DUK, CNK): their counts are left out only when the year's average shares behind the company's earnings per share are within 10% of the count that names no subsidiary.
  - Members a filing uses for a total rather than a class (Berkshire's `brka:EquivalentClassAMember`) are listed per issuer in `sharia_screener/data/share_classes.json` and left out of the class check.
  - An issuer can name one class differently in another filing: Alphabet's 10-Qs give class C on the balance sheet as `us-gaap:CommonClassCMember`, its 10-K as `goog:CapitalClassCMember`. Such a name is read as the listed class only when it is on file as an alias for that issuer, with the filing that shows they are the same (here the same count for the same date).
  - Units are matched by measure (`shares`), not by the filer's unit id (Berkshire's is `U_shares`).
  - **Limitation:** the count is the annual report's cover date, which can precede a later 10-Q balance-sheet date. The note's date shows how old it is.
- `as_of` names both periods, e.g. `balance sheet 2026-09-30; income FY 2025-07-01 to 2026-06-30`. The same dates are on `Financials` as `balance_sheet_date` and `income_period_end`, which the 18-month age check reads (README, Statement age).
- On an equal date, a later filing (restatement) wins. Differing values for the same tag, date and filing date make the figure undetermined (`None`).

**Interest-bearing debt:** see section 4b.

**Interest income** (annual period): see section 2 for the tags and how each is used.

**Rationale:** Taking each tag's latest value independently mixed quarters with years and added overlapping totals (e.g. `LongTermDebt` + `LongTermDebtCurrent`). When a figure can't be determined consistently, the SEC source returns `None` rather than a guess.

**Reports the feed lacks.** For some companies companyfacts runs one or two quarters behind. When SEC's list of filings has a 10-K or 10-Q for a later period than the feed's last total assets, each such report's own XBRL is read and added, and `estimation_notes` names it. Only figures for the whole company are added.

**Reports filed with a subsidiary.** Cinemark Holdings and Cinemark USA file one report and label both balance sheets with a company name, so neither is the unlabelled, whole-company one. The listed company's label is taken off when the cover page's own number (CIK) is the filer's and either the only labelled ticker is the filer's ticker, or the filer's share count has no label and every other company with a balance sheet has a labelled one. In any other case the figures stay unknown. A figure given both with and without the label keeps both apart.

## 4a) Share-count methods: equal weight and normalized
**Goal:** Purification per share that is right for each class of a multi-class issuer (owner ruling 2026-12-17: support both methods).

**Rule:**
- **Equal weight** counts every share once, all classes summed (section 4). It is `outstanding_shares`, and the headline `wash_amount_per_share` divides by it.
- **Normalized** weights each class by its economic rights per share (dividends and liquidation), in units of the class with the smallest rights: `normalized = sum(shares × weight)`, and the screened ticker's class gets `wash per share = non-permissible income × its weight / normalized`. Berkshire: Class A weight 1,500, Class B 1, so a BRK-A share carries 1,500 times a BRK-B share's purification. Alphabet, Meta and Graham Holdings: all classes weight 1, so normalized equals equal weight.
- **Source of the weights:** no SEC data set gives a class's economic rights as a number (XBRL has no standard conversion-ratio fact), so `sharia_screener/data/share_classes.json` lists them per issuer (CIK), with the class each ticker trades, the 10-K accession they were read from, and where in it. When the latest 10-K is newer than the one cited, a note asks for a re-check.
- **Unknown, never guessed:** normalized is unknown (`null`, with `unknown_reason`) when a filed class has no weight on file, the screened ticker's class is not on file, or the filing gives one count for several classes. It never falls back to equal weight.
- A single-class issuer (one undimensioned cover count, no per-class balance-sheet counts) has normalized = equal weight, weight 1.
- **Market cap** is one company-wide figure under both methods; the ratios do not depend on the method. Multiplying the screened class's price by either count would value every class at that class's price (for Berkshire, by B's price times A+B shares, about 1,500 times too low for the A shares).
- Output: `share_count_methods` in each computed result (JSON) holds `equal_weight` and `normalized` (shares, wash per share, investor wash amount, and for normalized the class and its weight), the per-class counts and weights, and `market_cap_basis`; the report has one line with both.

**Open (owner):** which method is the headline `wash_amount_per_share`; whether liquidation rights must be stated (GHC's 10-K states equal dividends only).

**Subsidiaries on the same cover.** A report filed jointly with subsidiaries counts each one's shares too (`dei:LegalEntityAxis`). They are left out when the company's own count is within 10% of the weighted average shares behind its yearly earnings per share; otherwise the count is unknown.

## 4b) Interest-bearing debt: the tag table
**Goal:** Count every interest-bearing debt line once, and say so when the tags cannot show that.

**Tag table:** `sharia_screener/data/balance_sheet_tags.json`, `debt`. Each us-gaap concept lists the parts of debt it holds by its taxonomy definition. The parts are short-term borrowings, current long-term debt, non-current long-term debt, current finance leases and non-current finance leases.

| Kind | Concepts (parts held) |
|---|---|
| Totals | `DebtAndCapitalLeaseObligations` (all five); `DebtCurrent` (short-term, current long-term, current leases); `LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities` (long-term and leases, both sides); `LongTermDebtAndCapitalLeaseObligations` / `…Current` (one side, with leases); `LongTermDebt` (both sides), `LongTermDebtCurrent`, `LongTermDebtNoncurrent`; `ShortTermBorrowings`; `FinanceLeaseLiability` / `…Current` / `…Noncurrent`, and the pre-ASC 842 `CapitalLeaseObligations*` |
| All debt in one figure | `DebtLongtermAndShorttermCombinedAmount` (short-term and long-term, both sides; no leases). Read only when no other total holds non-current long-term debt: beside separate lines it can be higher than they are (AVGO, 58,827m against 57,223m) or hold only part of the debt (WMT's leaves out short-term borrowings) |
| Instruments | short-term: `CommercialPaper`, `OtherShortTermBorrowings`, `LinesOfCreditCurrent`; any term: `LineOfCredit`, `NotesPayable`, `LoansPayable`, `NotesAndLoansPayable` (and their `…Current`); long-term: `LongTermLineOfCredit`, `LongTermNotesPayable`, `LongTermLoansPayable`, `LongTermNotesAndLoans`, `SeniorNotes*`, `ConvertibleNotesPayable*`, `ConvertibleLongTermNotesPayable`, `ConvertibleDebt*`, `OtherLongTermDebt*`, `SecuredDebt`, `UnsecuredDebt`, `LongtermCommercialPaperCurrentAndNoncurrent`; and 55 more found by going through every liability tag of the us-gaap 2025 taxonomy (bank loans, warehouse, subordinated, medium-term, related-party and FHLB borrowings, repurchase agreements). A new `…Current` instrument may be short-term or current long-term debt, so beside a long-term total it is unclear, not assumed to be inside it |

`BankOverdrafts` is not read: filers use it for book overdrafts held in accounts payable (GHC 10-Q 2026-09-30: "Cash overdrafts of $2.6 million … are included in accounts payable"). Disclosure concepts (`DebtInstrumentCarryingAmount`, fair values, maturities) are never read.

**Rules** (all tags at the one balance-sheet date of section 4):
1. **Identities.** `LongTermDebt = LongTermDebtCurrent + LongTermDebtNoncurrent`, and likewise for `FinanceLeaseLiability`, `CapitalLeaseObligations` and `LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities`. A missing part is derived from the total and the other part, e.g. `LongTermDebt − LongTermDebtCurrent` beside `DebtCurrent`. When all three are reported and the total differs (AMZN, QCOM), the parts are used, as they are the balance-sheet lines; a note names the total left out.
   `ShortTermBorrowings` equal to `LongTermDebtCurrent`, with no short-term instrument reported, is one line tagged twice and counts once. LITE, DVN and DOV each show one such line on the filed balance sheet.
2. **Totals first.** The reported totals must split into non-overlapping sets that cover every part any of them holds. If no such set exists, debt is **unknown**: TSLA tags `DebtCurrent` and `LongTermDebt` with no current portion, so the current debt could be counted twice. It is also unknown when the possible sets give different sums (HON's two readings differ by its finance leases). Otherwise the chosen totals are summed.
3. **Instruments.** An instrument wholly within the chosen totals' parts is taken to be inside them (HD's `SeniorNotes`), and must not exceed them. An instrument that spans covered and uncovered parts is **unknown**: KO's `NotesAndLoansPayable` may be a separate short-term line or its long-term notes again, and nothing says which. Instruments outside the totals are added when they do not overlap, as AKAM's current and long-term convertible notes are. A reported zero adds nothing, wherever it sits.
4. **Finance leases** are a separate component. Lease-only lines are counted under `debt_scope=borrowings_and_finance_leases` (the default since 2026-12-31) and left out under `borrowings`. Some totals hold leases by definition (`DebtCurrent`, `LongTermDebtAndCapitalLeaseObligations*`). For these, the lease part is subtracted when lease lines cover it (HD, TMO, UPS). Otherwise the total counts whole under `borrowings`, with the note "borrowings may include finance leases". This can only make the screen stricter.
5. **Parts with no tag** (e.g. no short-term borrowings) are counted as none, with a note.
6. **No debt tag at all is not no debt.** A filer may borrow under a tag of its own, which companyfacts leaves out. Debt is 0 ("reports no debt") only when the liabilities add up without a debt line: some of the non-debt liability lines in the table sum exactly to `LiabilitiesCurrent`, and some to total liabilities less `LiabilitiesCurrent` (`Liabilities`, else `LiabilitiesAndStockholdersEquity` less equity). ANET, ISRG and MPWR pass this check; CPRT, MNST and ZM tag a current line of their own, so their debt is unknown.
7. Conflicting figures for a tag at the date make debt **unknown**.
8. **Debt that may not be all of it.** Tags with no total of non-current long-term debt (an instrument such as `CommercialPaper` or `SeniorNotes`, short-term borrowings, or leases alone) do not show that nothing else is owed: VTR tags 17m of commercial paper beside 12,437m of debt. They count as all the debt only when the filed balance sheet shows it: its liabilities are exactly those tags plus lines the taxonomy defines as something else, with nothing left over (AKAM's convertible notes). The combined total counts only as a line of the balance sheet. Otherwise debt is unknown, and what was read is the low end of its range (section 6). A check that fails on another figure still decides the ruling.

When SEC debt is unknown and no range settles it (section 6), the result is `insufficient_data` and the reason is in `unknown_inputs` (section 5).

**Limits:**
- Debt inside a non-debt line is not seen. GHC's 10-Q shows a "vehicle floor plan payable" (inventory financing) of $123.8m inside accounts payable.
- A filer that puts finance leases inside a `LongTermDebt` line breaks the taxonomy's definition, and its leases are counted twice under the leases scope. This is stricter.
- Convertible notes are counted as debt whatever their coupon. Owner ruling 2026-12-23: a 0% note shown to be issued at full value will be left out; not coded yet.

## 5) Official sources only
**Owner rulings:** no estimate decides a screen (2026-12-23). Every figure comes from the body that publishes it, never from a service that does not say where its data is from (2026-12-31).

- A figure SEC reports is always used, **including 0** (e.g. a company with no debt).
- A figure SEC does not give, or that cannot be read from its tags, is unknown, and the result is `insufficient_data` naming it. Only an excluded activity still gives `non_compliant` without it.
- **Shares outstanding** follow the same rule: when the latest annual filing gives no complete count (section 4), it is unknown.
- Prices, exchange rates and what they leave unknown: `docs/PRICE-SOURCES.md`. The industry is the SEC's SIC code, and a Labor Department code can only exclude or flag (`docs/INDUSTRY-SOURCES.md`); where it is too broad the industry is unknown unless the caller passes a company review (`docs/COMPANY-REVIEWS.md`).
- If a figure used has no statement date, the screen is `insufficient_data` (`statement_date_unknown`).

## 6) Ranges for unclear figures
**Owner ruling (2026-12-30), `unclear_figures=decide_from_range`:** a figure that is unclear but provably within a range is checked at both ends. The worst end passes: pass. The best end fails: fail. Between them, or without the end that matters: unknown. A range is never an estimate. Each end is a filed figure or a sum of filed figures, and `decided_from_range` names them.

**The balance sheet's own structure.** companyfacts does not say which figures are lines of the balance sheet and which are note figures already inside one. The filing's calculation linkbase does (`*_cal.xml`, or the `.xsd` for filers that embed it, e.g. MSFT): the lines under one total never overlap, and a line under the filer's own tag is listed even though companyfacts has no figure for it. Without it, only totals are used.

| Figure | Low end | High end |
|---|---|---|
| Debt | The debt lines of the balance sheet, or one debt tag where the balance sheet shows none for that part, or the tags read when they may not be all (section 4b, rule 8); reported finance leases come off a line that may hold them. 0 with no debt tag | Total liabilities less the balance-sheet lines that by definition hold no borrowing (`ranges.not_debt`) |
| Securities | The current investment line; 0 for long-term investments that are not split | Every investment line and tag added up, even where one may hold another; a line under the filer's own tag gets all of its total that the lines beside it do not explain |
| Non-permissible income | Prohibited segment revenue | That plus the wider income line, under the conditions below |
| Tangible assets, with no property figure or only parts of the inventory | The property, inventory and operating-lease right-of-use assets that are reported | Total assets less the lines that are never physical (`ranges.not_real_assets`) |

**Why the high end of debt holds.** Debt is a liability, so it cannot exceed total liabilities less what is not debt. "Total" is the larger of `Liabilities` and the balance-sheet total less the smallest equity figure. It is `Liabilities` alone when the filed balance sheet shows only equity lines beside it and they add up exactly, so minority interests do not count as owed. "Other liabilities" and disposal-group lines are never taken off, as they may hold debt. Accrued liabilities are taken off only beside debt lines for all current debt: FedEx puts 2,051m of current debt inside its accrued liabilities. Adding up the known debt tags would not be a bound: Deere's 40,612m of long-term debt is under `de_LongTermDebtAndFinanceLeasesNoncurrent`.

**When a wider income line bounds interest income.** All of these must hold, or it stays unknown:
- the tag's definition holds all interest income (never `InvestmentIncomeNet`, which is after expense);
- it is a line of the filed income statement, and no other line there may hold interest income by its name (VTR has `InterestAndDividendIncomeOperating` beside `InterestAndOtherIncome`; JCI has the tag only in a note);
- none of the filer's captions for it says net, loss, expense or charge (COST: "Interest income and other, net"; FAST: "Interest income");
- prohibited segment revenue was read in full, and is added.

**Required figures.** Debt, income, assets, tangible assets and the share count are needed for a compliant verdict; a range stands in for one only when it passes every check of the deciding methods. One failed check of a deciding method is `non_compliant` whatever else is missing (owner ruling 2026-12-31).

**Purification.** With non-permissible income in a range, `purification.status` is `maximum`: `purification.maximum` holds the most that can be owed, rounded up. The `wash_*` fields stay `null`, as they hold exact amounts only.

**Limits:**
- Debt inside accounts payable is not seen (section 4b), nor investments inside a line called other assets, nor interest a filer counts inside plain revenue.
- A total that may hold finance leases, with no lease figure to take off, counts whole at the low end too (owner ruling 2026-12-23).
- `npi_denominator=revenue_plus_interest` needs the exact interest income, so it stays unknown.

## 7) Foreign companies: 20-F, 40-F and 6-K
Code: `foreign_filings.py`, `ifrs_statements.py`, `statement_lines.py`, `currency.py`, `depositary_receipts.py`, `cover_page.py`.

**Forms.** 20-F and 40-F (and full amendments) are annual reports. A 6-K gives a balance sheet as a 10-Q does, where it carries XBRL statements; most do not. A 6-K never gives annual income, with one exception in companyfacts: a fact marked `FY` that covers 350–380 days (Canadian National files its annual statements on 6-K).

**One taxonomy.** The latest annual filing's own total assets decide: `ifrs-full:Assets` makes it an IFRS filer, and every figure is then IFRS. A company that changed (Honda, Toyota) still has old us-gaap figures in companyfacts, and they are not read. us-gaap filers use the tags of sections 1–4.

**IFRS figures come from the filing, not companyfacts.** companyfacts had no IFRS fact filed after early April 2026 when checked on 2026-12-30, and it drops the filer's own tags. The provider reads the XBRL instance and calculation linkbase of the latest annual filing and of the latest 6-K with a balance sheet.

**Every line is accounted for.** `sharia_screener/data/ifrs_tags.json` gives each standard tag its role and meaning, and lists filers' own tags by the label in the filing cited.
- The asset and liability lines must add up to the filed totals, within rounding. If they do not, debt, securities and tangible assets are unknown.
- **Debt** is the sum of the borrowings lines. It is known only when every other liability line is known to hold no debt. A line that may hold debt, or a tag not in the table, makes it unknown, and the reason names the line. This is how an incomplete total is caught.
- "Other financial liabilities", hedging and fair-value lines are cleared only when the filer's own `ifrs-full:Borrowings` total equals the borrowings lines read. Liabilities held for sale are never cleared.
- **Leases:** IFRS 16 has one kind of lease, so all lease liabilities are treated as finance leases are (`debt_scope`). Leases inside a borrowings line with no filed split count as debt, which is stricter. Lease liabilities that the notes give and no balance-sheet line shows may sit in "other liabilities" (RELX, Novo Nordisk), so debt with leases is a range: the lines read, up to those plus the leases in the notes. A company with right-of-use assets and no lease liability in the data (Ferrari) has no high end: it can fail the debt check, not pass it.
- **Securities** follow the same rule: an unsplit "other financial assets" line makes them unknown. **Restricted cash** on its own line counts as cash.
- **Tangible assets** are property, ships, investment property, right-of-use assets and inventory. Royalty and stream interests, exploration assets and concession assets are left unclear.
- **Interest income** is `RevenueFromInterest` or another interest-only tag. It is unknown when interest-only figures disagree, or when cash interest received is over 1.25 times it. `FinanceIncome` may hold dividends and gains, so it is only named as a rough upper bound.

**us-gaap foreign filers.** Debt is unknown unless a tag totals the long-term debt. Alibaba's companyfacts show 55,861m yuan of convertible notes; the 193,159m of bank borrowings and senior notes are under its own tags.

**Currency.** All figures are taken in the currency of total assets. Convenience translations into US dollars are ignored, since they cover only some figures. Amounts are converted at one rate, the Federal Reserve's H.10 noon rate on the balance-sheet date or up to 7 days before. `market_cap_basis.statement_currency` gives the rate, date and source. Ratios to total assets do not depend on it. With no rate the market-cap method and the purification amount are unknown.

**Depositary shares.** Market cap is ordinary shares / ordinary shares per listed share × the listed share's price at the statement date.
- The ratio comes from the annual filing's cover page (its wording or `dei:EntityListingDepositoryReceiptRatio`), else from `sharia_screener/data/depositary_receipts.json`, which cites the filing each was read in. Two sources that differ, or a depositary share with no filed ratio, leave the market cap unknown.
- The count is the cover page's, or the statements' own when that is up to 10% lower, since a cover count may hold treasury shares (BP, Novo Nordisk). Shares held as receipts are part of the ordinary count and not added. A class with no rights on file leaves the count unknown.
- **Check:** the filed count over the ratio must be within 10% of the weighted average shares behind the filing's earnings per share. If not, the market cap is unknown. A price jump that looks like a split or a ratio change since the count also makes it unknown. Ratios in use (0.5, 1, 2, 3, 5, 8, 10) differ by far more than that.
- The count must be dated within 120 days before the statement date, as for US filers. Companies that give a count only once a year have no market cap at their half-year date (AstraZeneca, National Grid, Rio Tinto, Shell).
- Only `market_cap_date=statement_date` is computed; the averaged methods are unknown for these companies.

**Open (owner):** whether royalty and stream interests, exploration assets and concession assets are tangible; whether metal-stream obligations (BHP's other financial liabilities, 5,923m) are debt; whether `FinanceIncome` may stand as an upper bound; whether the 120-day limit suits half-yearly filers.

## 8) Newly listed companies: the IPO prospectus

Until a company files its first 10-K, 10-Q, 20-F or 40-F, SEC's data feed has no figures of it. Its newest prospectus (424B1, 424B3 or 424B4) that prints a balance sheet is read instead; one filed report ends this.

- **Balance sheet:** the latest one printed. Each line is sorted by its label (`sharia_screener/data/printed_labels.json`). The lines must add up to the printed total assets and total liabilities, and the two sides must be equal; else every figure is unknown. A line that may or may not be debt, a security or a real asset gives a range (section 6).
- **Income:** the latest full year, as for other companies, never the part-year columns. Interest income counts only when one line names interest income alone.
- **Whose statements:** the first balance sheet, and those that repeat one of its totals for the same date. Statements of a business the company bought (Vimeo in Bending Spoons' prospectus) are not used.
- Pro forma and "as adjusted" columns, and translations into US dollars for convenience, are never read. A currency the statement does not name is unknown.
- **Market cap:** there was no market price on the balance-sheet date, so it is the IPO price times the shares outstanding when the IPO closed (`datasources/new_listing.py`, owner ruling 2026-12-31). The prospectus (424B4 or 424B1, filed within 120 days after the balance sheet) gives the price and the counts with and without the underwriters' option. The 8-K or 6-K on the closing gives the day and says which count was true. An option taken up after the closing is not counted.
  - Classes without dividends are left out, as are shares a wholly owned subsidiary holds. Classes are added up only where the prospectus says their rights are identical except for votes and conversion.
  - Depositary shares, a partly used option, two different counts or prices, or numbers that do not match between the two filings: unknown.

**Open (owner):** whether convertible notes that became shares at the listing still count as debt (they do now, as the balance sheet shows them).

## 9) The lenient rules (`owner_lenient`)

A second set beside the default, for the owner to compare. It is the project's own, not a scholar's, and never the default. Everything else follows `owner_default`.

**Named rights (`tangible_scope=physical_and_named_rights`).** Patents, trademarks, brands, licenses, copyrights and software count as real assets, at book value. The filing's note splits intangible assets by kind (`FiniteLivedIntangibleAssetsByMajorClassAxis` and its indefinite twin), and the words that decide are in `sharia_screener/data/named_rights.json`.
- Goodwill and customer relationships never count.
- A kind in doubt ("other", "marketing-related", research in progress, a contract), or no split at all, raises only the highest possible figure (section 6).
- Kinds that add up to more than their total are not used. Only US 10-K and 10-Q filings are read.

**Either base (`headline_basis=either_may_pass`).** Debt and deposits each pass within 30% of market cap or of total assets. An unknown base never fails a stock, and one known pass is enough.

**Open (owner):** whether kinds in doubt should count.

## 10) Interest income a filing does not give (`undisclosed_interest`)

Default `fed_rates_doubled` (owner ruling 2026-12-31); `owner_lenient` uses `fed_rates`; `stay_unknown` turns the estimate off.

**The estimate.** For each month of the income period: all cash and investments, at the larger of the two balance sheets around it, times the highest rate of that month in the Federal Reserve's H.15 release (Treasury yields, federal funds, commercial paper), divided by 12. Every investment line is added even where one may hold another. `fed_rates_doubled` multiplies the total by two. The rates ship in `data/fed_monthly_rates.json`; a later month is read from the Federal Reserve.

**What it can do.** It can pass the income check, never fail it. A filed figure, or a filed upper bound that is lower, is always used instead. A result that rests on it lists `non_permissible_income` in `estimated_inputs`, and the report says ESTIMATED. The amount to give away always uses the doubled figure, with `purification.estimated` true: it is an estimate, not a guaranteed maximum.

**When there is none.** The income stays unknown when the company also lends (a notes, loans or financing receivable is reported); its statements are not in US dollars; it reports no cash or investments; or what it holds, or its prohibited segment revenue, is not fully known.

**The check behind the margin (2026-12-31).** 999 yearly reports from about 180 companies, 2019 to 2026, that do give their interest income, without lenders and excluded businesses. In 33 of them interest was over 5% of revenue.

| Times | Passed though really over 5% | Real interest above the estimate |
|---|---|---|
| 1 | 1 of 33 (Zscaler 2024, at the limit) | 15.0% |
| 1.5 | 0 | 8.4% |
| 2 | 0 | 5.3% |
| 3 | 0 | 2.4% |

The middle company earned about 0.6 of the estimate. Real interest is above it mostly where a company earns on something else, such as customers' money. Limits of the check: 33 is a small group, and a company that leaves its interest out may differ from one that reports it. No standard read describes such an estimate; it is this project's own.

---

### Output Transparency
All estimates are explicitly noted in the output under `estimation_notes`, for example:

```json
"estimation_notes": [
  "interest_bearing_deposits estimated from cash and cash equivalents",
  "non_permissible_income includes SEC-reported interest income (InvestmentIncomeInterest, FY 2025-01-27 to 2026-01-25)",
  "non_permissible_income coverage: complete"
]
```
