# Estimation Notes (Unified Provider)

The **unified provider** uses SEC filings + yfinance market data. Some required fields are not explicitly reported in public filings, so we apply transparent, documented heuristics. These estimates are always flagged in the output under `estimation_notes`.

## 1) Interest‑bearing deposits
**Goal:** Estimate interest‑bearing deposits for the AAOIFI ratio screen.

**Heuristic:**
- Use **cash and cash equivalents** from yfinance balance sheet when available.
- If cash is not available, assume **0**.

**Rationale:** Public filings don’t provide a clean “interest‑bearing deposits” tag for non‑financial companies. Cash equivalents are the closest observable proxy. If missing, we avoid guessing and default to 0 (flagged).

## 2) Non‑permissible income
**Goal:** Estimate non‑permissible income for purification and the 5% screen.

**Heuristic (priority order):**
1. **Interest income from SEC** (interest‑specific tags only) → treated as non‑permissible.
2. **Segment revenues** from SEC XBRL → prohibited segments summed and added.
3. If neither exists, fall back to **business summary keyword** estimate:
   - Prohibited keyword match → **5% of total income**
   - No match → **0%**

**Rationale:** Interest income is explicitly reported in filings and is a legitimate non‑permissible component. Segment-level revenue provides a more precise split when available; otherwise, the keyword fallback is a conservative proxy.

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
- `as_of` names both periods, e.g. `balance sheet 2026-09-30; income FY 2025-07-01 to 2026-06-30`.
- On an equal date, a later filing (restatement) wins. Differing values for the same tag, date and filing date make the figure undetermined (`None`).

**Interest-bearing debt** (all at the balance-sheet date):
1. If `DebtCurrent` is reported: `DebtCurrent` + non-current long-term debt (`LongTermDebtNoncurrent`, else `LongTermDebt − LongTermDebtCurrent`). If the non-current part can't be determined, debt is undetermined (`None`), because `DebtCurrent` already holds the current portion of long-term debt.
2. Otherwise: long-term debt (`LongTermDebt`, which includes its current portion; else `LongTermDebtCurrent` + `LongTermDebtNoncurrent` as reported) + short-term borrowings (`ShortTermBorrowings`, else `CommercialPaper`).

**Interest income** (annual period): the first tag reported, most inclusive first — `InterestAndDividendIncomeOperating`, `InterestIncome`, `InvestmentIncomeInterest`, `InterestIncomeNonoperating`. Tags are never added together.

**Rationale:** Taking each tag's latest value independently mixed quarters with years and added overlapping totals (e.g. `LongTermDebt` + `LongTermDebtCurrent`). When a figure can't be determined consistently, the SEC source returns `None` rather than a guess.

---

### Output Transparency
All estimates are explicitly noted in the output under `estimation_notes`, for example:

```json
"estimation_notes": [
  "interest_bearing_deposits estimated from cash and cash equivalents",
  "non_permissible_income estimated at 0% (no prohibited keywords found)"
]
```
