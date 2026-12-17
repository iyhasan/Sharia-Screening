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
**Goal:** Determine tangible assets for the 33.33% asset‑composition screen.

**Heuristic:**
- Use **Net Tangible Assets** when reported.
- Otherwise, sum **PPE + Inventory + Receivables + Operating Lease ROU Assets** when available.

**Rationale:** This uses reported line items to approximate tangible/operating assets without manual input.

## 4) SEC periods and tag precedence
**Goal:** Every ratio input comes from one consistent filing period, and no amount is counted twice.

**Periods:**
- **Income items** (revenue, interest income) come from the latest **annual** entry: a 10-K (or 10-K/A, 10-KT) fact with `fp = FY` and a 350–380 day duration. Quarterly and year-to-date 10-Q figures are never used. Interest income must cover exactly the same period as revenue.
- **Balance-sheet items** (assets, debt, cash, tangible-asset components) are instants, all read at **one date**: the latest `Assets` instant on or after the annual period's end. A tag not reported at that date is treated as missing; an older value is never used.
- **Shares outstanding** come from the `dei` cover-page fact `EntityCommonStockSharesOutstanding` dated on or after the balance-sheet date.
- **Dual-class issuers** (GHC, GOOGL, META) tag that fact once per share class (`us-gaap:StatementClassOfStockAxis`), and companyfacts drops every dimensioned fact, so it has no count for them. The provider then reads the **latest annual filing's own XBRL instance** (`SecFilingSource`) and sums the cover-page count over every class, e.g. GHC `CommonClassA 964001 + CommonClassB 3397834 = 4361835`. The note names the form, accession, date and each class summed.
  - The sum is used only when it is complete: every class with a per-class `CommonStockSharesOutstanding` on that filing's latest balance sheet must have a cover-page count, all counts share one date, carry no other dimension, and agree when repeated. Otherwise there is no SEC figure (never a partial sum), a note gives the reason, and the Yahoo fallback (section 5) applies.
  - If the filing reports one undimensioned count, that count is used.
  - **Limitation:** the count is the annual report's cover date, which can precede a later 10-Q balance-sheet date; it is not held to the "on or after the balance-sheet date" rule above. The note's date shows how old it is.
- `as_of` names both periods, e.g. `balance sheet 2026-09-30; income FY 2025-07-01 to 2026-06-30`.
- On an equal date, a later filing (restatement) wins. Differing values for the same tag, date and filing date make the figure undetermined (`None`).

**Interest-bearing debt** (all at the balance-sheet date):
1. If `DebtCurrent` is reported: `DebtCurrent` + non-current long-term debt (`LongTermDebtNoncurrent`, else `LongTermDebt − LongTermDebtCurrent`). If the non-current part can't be determined, debt is undetermined (`None`), because `DebtCurrent` already holds the current portion of long-term debt.
2. Otherwise: long-term debt (`LongTermDebt`, which includes its current portion; else `LongTermDebtCurrent` + `LongTermDebtNoncurrent` as reported) + short-term borrowings (`ShortTermBorrowings`, else `CommercialPaper`).

**Interest income** (annual period): the first tag reported, most inclusive first — `InterestAndDividendIncomeOperating`, `InterestIncome`, `InvestmentIncomeInterest`, `InterestIncomeNonoperating`. Tags are never added together.

**Rationale:** Taking each tag's latest value independently mixed quarters with years and added overlapping totals (e.g. `LongTermDebt` + `LongTermDebtCurrent`). When a figure can't be determined consistently, the SEC source returns `None` rather than a guess.

## 5) Yahoo fallback for missing SEC figures
**Goal:** Use SEC figures wherever SEC reports them, and show when another source filled a gap.

**Rule:**
- A figure SEC reports is always used, **including 0** (e.g. a company with no debt).
- Only when SEC has no figure (`None`) does the provider take Yahoo Finance's value for debt, total income, total assets, tangible assets, cash, or shares outstanding. Each such field is named in `estimation_notes`, e.g. `total_assets taken from Yahoo Finance (no SEC figure); its period may differ from as_of`.
- If neither source has the figure, the screen ends in `insufficient_data`, naming the field.
- Yahoo's shares outstanding is `impliedSharesOutstanding` (market cap / price, every share class), else `sharesOutstanding`, which counts one class only for dual-class issuers. Shares reach Yahoo only after both companyfacts and the filing's per-class count (section 4) have no figure.
- Yahoo's total income is the `Total Revenue` row, else `Operating Revenue` (yfinance 1.x has only the latter).

**Limitation:** Yahoo's statements carry no period we can match against the SEC `as_of`, so a fallback figure may come from a different year or quarter. It is not period-checked; the note is the only signal.

---

### Output Transparency
All estimates are explicitly noted in the output under `estimation_notes`, for example:

```json
"estimation_notes": [
  "interest_bearing_deposits estimated from cash and cash equivalents",
  "non_permissible_income includes SEC-reported interest income"
]
```
