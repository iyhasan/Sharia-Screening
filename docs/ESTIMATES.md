# Estimation Notes (Unified Provider)

The **unified provider** uses SEC filings + yfinance market data. Some required fields are not explicitly reported in public filings, so we apply transparent, documented heuristics. These estimates are always flagged in the output under `estimation_notes`.

## 1) Interest‑bearing deposits
**Goal:** Estimate interest‑bearing deposits for the AAOIFI ratio screen.

**Heuristic:**
- Use **cash and cash equivalents** (SEC, else Yahoo Finance; see §5) as the deposits figure, flagged in `estimation_notes`.
- If no cash figure is available, deposits are **unknown**: the deposits screen is `unknown` and named in `unknown_inputs`, so the stock can be `non_compliant` on another screen but never `compliant`. They are never assumed to be 0.

**Rationale:** Public filings don’t provide a clean “interest‑bearing deposits” tag for non‑financial companies. Cash equivalents are the closest observable proxy. Without it there is nothing to estimate from, and a 0 would pass the deposits screen on no data.

## 2) Non‑permissible income
**Goal:** Estimate non‑permissible income for purification and the 5% screen.

**Sources (added together when both exist):**
1. **Interest income from SEC** (interest‑specific tags only) → treated as non‑permissible.
2. **Segment revenues** from SEC XBRL → prohibited segments summed and added.
3. If the filer reports no interest income, non‑permissible income is **unknown**, not 0 (owner ruling 2026‑12‑17), even when prohibited segment revenue is found: that revenue is then only part of the total and is quoted in the reason. The 5% screen is `unknown`, the verdict cannot be `compliant`, and no purification amount is given. It is never guessed from business‑summary keywords.

**Rationale:** Interest income is explicitly reported in filings and is a legitimate non‑permissible component. Segment-level revenue provides a more precise split when available. A keyword guess (formerly 5% on a match, else 0%) put an unmeasured figure exactly on, or far under, the 5% threshold, so it decided the screen and the wash amount without data.

## 3) Tangible assets
**Goal:** Determine tangible assets for the asset‑composition screen (minimum 0.3333 of total assets; see AAOIFI SS 21 clause 3/19 below).

**Owner ruling (2026‑12‑17):** tangible assets are **real assets only**: PP&E, inventory, right‑of‑use and other physical assets. Cash, receivables, securities, goodwill, intangibles and deferred tax never count. "Net tangible assets" (equity minus intangibles, net of liabilities) is never used: SEC `NetTangibleAssets` and Yahoo's "Net Tangible Assets" rows are not read.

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
| Inventory | `InventoryNet`, else `InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings` | inventory net of reserves (the second, used by GHC, is also net of customer advances) |
| Operating‑lease ROU | `OperatingLeaseRightOfUseAsset` | operating‑lease right‑of‑use assets |

**Rules:**
- **Property counts the largest reported property tag once, never their sum.** The tags can overlap: Apple's `PropertyPlantAndEquipmentNet` already includes its finance‑lease ROU (also tagged `FinanceLeaseRightOfUseAsset`), while Walmart reports it as a separate line, and companyfacts cannot say which. Taking the largest never double‑counts. When the parts are separate it understates, which can only fail a company, never pass it. Every tag left out is named in `estimation_notes`.
- **Tangible assets = property + inventory + operating‑lease ROU.** These are separate balance‑sheet lines (current inventory, non‑current PP&E). The operating‑lease ROU asset is assumed not to be inside PP&E. ASC 842 lets a filer put it in another line and only disclose which line (an XBRL extensible‑list fact that companyfacts does not carry), so this is an open question on the rule.
- **Missing data:**
  - No property tag at the balance‑sheet date: tangible assets are **unknown**. Every operating company has some PP&E, so a missing tag means a tag the screener does not read, not zero.
  - No inventory or no operating‑lease ROU tag at that date: **counted as none**, with a note (`no inventory reported, counted as none`). A software company has no inventory line and a company without leases has no ROU line. Counting them as none can only understate tangible assets. This is a judgement call, recorded as an open question on the "Tangible assets composition" rule.
  - A component reported at that date with conflicting values is **unknown**, not none.
- Biological assets and timber have no general us‑gaap tag here; filers under IFRS (20‑F) are not covered by this tag set.

**Yahoo Finance fallback** (only when SEC gives no figure; noted as taken from Yahoo): `Net PPE` + `Inventory` from the latest annual balance sheet. Yahoo's `Net PPE` sometimes already includes lease ROU assets (GHC's does), so no lease row is added. No `Net PPE` row means unknown; no `Inventory` row counts as none with a note.

**AAOIFI text:** SS 21 clause 3/19 (trading in shares of a company whose assets mix tangible assets, benefits, cash and debts) requires the market value of tangible assets, benefits and rights to be "not be less than 30% of the total assets value". The footnote to clause 3/1 and the Shari'ah basis (Appendix (b), item 18) say one third. The screener keeps 0.3333 of total assets at book value until the owner decides (open question on the rule). SS 59 (Sale of Debt, 2018) clause 8/1, read in an SBP-annotated copy, appears to lift the minimum for operating companies; this is not applied.

## 4) SEC periods and tag precedence
**Goal:** Every ratio input comes from one consistent filing period, and no amount is counted twice.

**Periods:**
- **Income items** (revenue, interest income) come from the latest **annual** entry: a 10-K (or 10-K/A, 10-KT) fact with `fp = FY` and a 350–380 day duration. Quarterly and year-to-date 10-Q figures are never used. Interest income must cover exactly the same period as revenue.
- **Balance-sheet items** (assets, debt, cash, tangible-asset components) are instants, all read at **one date**: the latest `Assets` instant on or after the annual period's end. A tag not reported at that date is treated as missing; an older value is never used.
- **Shares outstanding** come from the `dei` cover-page fact `EntityCommonStockSharesOutstanding`. The provider always reads the **latest annual filing's own XBRL instance** (`SecFilingSource`), because companyfacts drops every dimensioned fact and so cannot tell a one-class count from an all-class one.
  - **Which filing:** the newest 10-K, 10-KT or a full amendment. A 10-K/A without a cover count and balance-sheet figures at its report date (typically Part III only) is skipped for the original.
  - **One undimensioned cover count, nothing per class:** that is the count. The companyfacts value (the same fact, dated on or after the balance-sheet date, possibly from a later 10-Q) is used if present, else the filing's.
  - **Per-class cover counts** (GHC, GOOGL, META, BRK): summed over every class, e.g. GHC `CommonClassA 964001 + CommonClassB 3397834 = 4361835`. The note names the form, accession, date and each class. The sum is used only when it is complete: every class with a per-class `CommonStockSharesOutstanding` on the latest balance sheet has a cover count (balance-sheet facts on another axis, such as Meta's equity-statement `StatementEquityComponentsAxis`, are not classes; where the balance sheet also gives an undimensioned total, the classes must add up to it); all counts share one date, carry no other dimension and agree when repeated; an undimensioned cover count beside them must equal their sum (a filer may tag one class without a dimension). Otherwise there is no SEC figure (never a partial sum), the companyfacts value is not used either, a note gives the reason, and the Yahoo fallback (section 5) applies.
  - Members a filing uses for a total rather than a class (Berkshire's `brka:EquivalentClassAMember`) are listed per issuer in `sharia_screener/data/share_classes.json` and left out of the class check.
  - Units are matched by measure (`shares`), not by the filer's unit id (Berkshire's is `U_shares`).
  - **Limitation:** the count is the annual report's cover date, which can precede a later 10-Q balance-sheet date. The note's date shows how old it is.
- `as_of` names both periods, e.g. `balance sheet 2026-09-30; income FY 2025-07-01 to 2026-06-30`. The same dates are on `Financials` as `balance_sheet_date` and `income_period_end`, which the 18-month age check reads (README, Statement age).
- On an equal date, a later filing (restatement) wins. Differing values for the same tag, date and filing date make the figure undetermined (`None`).

**Interest-bearing debt** (all at the balance-sheet date):
1. If `DebtCurrent` is reported: `DebtCurrent` + non-current long-term debt (`LongTermDebtNoncurrent`, else `LongTermDebt − LongTermDebtCurrent`). If the non-current part can't be determined, debt is undetermined (`None`), because `DebtCurrent` already holds the current portion of long-term debt.
2. Otherwise: long-term debt (`LongTermDebt`, which includes its current portion; else `LongTermDebtCurrent` + `LongTermDebtNoncurrent` as reported) + short-term borrowings (`ShortTermBorrowings`, else `CommercialPaper`).

**Interest income** (annual period): the first tag reported, most inclusive first — `InterestAndDividendIncomeOperating`, `InterestIncome`, `InvestmentIncomeInterest`, `InterestIncomeNonoperating`. Tags are never added together.

**Rationale:** Taking each tag's latest value independently mixed quarters with years and added overlapping totals (e.g. `LongTermDebt` + `LongTermDebtCurrent`). When a figure can't be determined consistently, the SEC source returns `None` rather than a guess.

## 4a) Share-count methods: equal weight and normalized
**Goal:** Purification per share that is right for each class of a multi-class issuer (owner ruling 2026-12-17: support both methods).

**Rule:**
- **Equal weight** counts every share once, all classes summed (section 4). It is `outstanding_shares`, and the headline `wash_amount_per_share` divides by it.
- **Normalized** weights each class by its economic rights per share (dividends and liquidation), in units of the class with the smallest rights: `normalized = sum(shares × weight)`, and the screened ticker's class gets `wash per share = non-permissible income × its weight / normalized`. Berkshire: Class A weight 1,500, Class B 1, so a BRK-A share carries 1,500 times a BRK-B share's purification. Alphabet, Meta and Graham Holdings: all classes weight 1, so normalized equals equal weight.
- **Source of the weights:** no SEC data set gives a class's economic rights as a number (XBRL has no standard conversion-ratio fact), so `sharia_screener/data/share_classes.json` lists them per issuer (CIK), with the class each ticker trades, the 10-K accession they were read from, and where in it. When the latest 10-K is newer than the one cited, a note asks for a re-check.
- **Unknown, never guessed:** normalized is unknown (`null`, with `unknown_reason`) when a filed class has no weight on file, the screened ticker's class is not on file, the filing gives one count for several classes, or the count came from Yahoo. It never falls back to equal weight.
- A single-class issuer (one undimensioned cover count, no per-class balance-sheet counts) has normalized = equal weight, weight 1.
- **Market cap** is the provider's company-wide figure (Yahoo `marketCap`, all classes) under both methods; the ratios do not depend on the method. Multiplying the screened class's price by either count would value every class at that class's price (for Berkshire, by B's price times A+B shares, about 1,500 times too low for the A shares).
- Output: `share_count_methods` in each computed result (JSON) holds `equal_weight` and `normalized` (shares, wash per share, investor wash amount, and for normalized the class and its weight), the per-class counts and weights, and `market_cap_basis`; the report has one line with both.

**Open (owner):** which method is the headline `wash_amount_per_share`; whether liquidation rights must be stated (GHC's 10-K states equal dividends only); whether Yahoo's implied count (market cap / price of the screened class, itself a market-weighted normalized count in that class's units) may stand in as either count.

## 5) Yahoo fallback for missing SEC figures
**Goal:** Use SEC figures wherever SEC reports them, and show when another source filled a gap.

**Rule:**
- A figure SEC reports is always used, **including 0** (e.g. a company with no debt).
- Only when SEC has no figure (`None`) does the provider take Yahoo Finance's value for debt, total income, total assets, tangible assets, cash, or shares outstanding. Each such field is named in `estimation_notes`, e.g. `total_assets taken from Yahoo Finance (no SEC figure); its period may differ from as_of`.
- If neither source has the figure, the screen ends in `insufficient_data`, naming the field.
- Yahoo's shares outstanding is `impliedSharesOutstanding` (market cap / price, every share class), else `sharesOutstanding`, which counts one class only for dual-class issuers. Shares reach Yahoo only when the latest annual filing gives no complete count (section 4); a Yahoo count leaves the normalized count unknown.
- Yahoo's total income is the `Total Revenue` row, else `Operating Revenue` (yfinance 1.x has only the latter).

**Statement dates:** a Yahoo figure brings its statement's date (the latest column of Yahoo's balance sheet or income statement) into the age check: `balance_sheet_date` and `income_period_end` are the oldest dates behind the figures used, so an old Yahoo statement can make the screen `stale_financials`. If any figure used has no date, the statement date is unknown and the screen is `insufficient_data` (`statement_date_unknown`).

**Limitation:** a Yahoo figure may still come from a different year or quarter than the SEC `as_of`; only its age is checked, and the note is the only other signal.

---

### Output Transparency
All estimates are explicitly noted in the output under `estimation_notes`, for example:

```json
"estimation_notes": [
  "interest_bearing_deposits estimated from cash and cash equivalents",
  "non_permissible_income includes SEC-reported interest income"
]
```
