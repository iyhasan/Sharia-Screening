# Your own company reviews

The SEC gives each company one industry code, and some codes are too broad: 6798 covers
warehouse owners and casino landlords alike. The package does not guess. It answers
`insufficient_data` (`industry_unknown`) and ships no opinions on such companies.

If you have read what a company does, pass your reading in:

```python
screen_ticker("PLD", provider, company_reviews={
    "1045609": {                       # SEC CIK
        "name": "Prologis, Inc.",
        "tickers": ["PLD"],
        "classification": "permitted",
        "category": "real_estate",
        "reason": "Owns warehouses",
        "sources": [{"title": "Form 10-K 2025", "url": "https://www.sec.gov/..."}],
        "status": "approved",
    },
})
```

On the command line: `--company-reviews reviews.json`, or `SHARIA_COMPANY_REVIEWS_PATH`. The file
is the same mapping, or that mapping under `companies`.

| `classification` | `proposed` | `approved` |
|---|---|---|
| `prohibited` (needs `clause`) | Excluded | Excluded |
| `mixed` | Industry unknown | Screened only with `prohibited_sales` (below); else industry unknown |
| `permitted` | Industry unknown | Screened |
| `review` (needs `flag`) | The flag only | The flag only |

- A review never lifts another exclusion.
- Card networks need one: SEC files Visa and Mastercard under 7389, business services, which is
  permitted. Without your `prohibited` entry only the figures can stop them. On 2026-12-31 they did not stop
  Mastercard under `ojk`.
- Weapons makers need one too: their SEC codes only add the flag
  `weapons_review`, which stops nothing. On 2026-12-31, without an
  entry, Elbit passed most profiles, `aaoifi` included, and Lockheed Martin passed `sc_malaysia`,
  `ftse_yasaar`, `al_rajhi` and `ojk`.
- While the industry is unknown the figures are still screened: a failed check gives `non_compliant`,
  with the review flag `industry_unknown`. A pass is never reported.
- A prohibited entry matches by CIK or ticker. Any other needs the CIK, because tickers are reused.
- The result's `industry_matches` and report show the review with its sources.
- Every entry is checked before the first screen. A missing or misspelt field raises
  `ValidationError`.
- An approved entry can turn "unknown" into a pass. That judgment is yours, not the package's.

## Citing a mixed company's prohibited sales

An approved `mixed` entry says part of the business is prohibited, so it clears nothing until that
part is known. This is the project's precaution, not a scholar's ruling. Cite what the filing
publishes:

```python
"prohibited_sales": {
    "period_start": "2025-01-01",      # the fiscal year the figures are for
    "period_end": "2025-12-31",
    "lines": [{
        "line": "Premium revenues, Commercial",
        "amount": 31387000000,         # US dollars, never a float
        "holds": "only",               # "only" prohibited sales, or "some"
        "quote": "Commercial 31,387 34,416 29,050 (in millions)",
        "url": "https://www.sec.gov/...",
    }],
    "covers_all": "...",               # optional: why no prohibited sales lie outside these lines
}
```

Where the filing states a share of sales, a line gives that instead of `amount`, with the sales it is
a share of:

```python
{
    "line": "Alcohol, Chili's",
    "percent_allowed": "91.1",         # text, as printed; or "percent" for the prohibited share
    "quote": "Food and non-alcoholic beverage sales accounted for 91.1% of ... sales",
    "of_amount": 5297000000,
    "of_quote": "Company sales $ 5,297.0",
    "holds": "only",
    "url": "https://www.sec.gov/...",
}
```

- A printed share is rounded: 8.8% counts as 8.75% at least and 8.85% at most. Keep its zeros,
  because "10.0" is closer than "10".
- **Least:** the sum of the `only` lines. **Most:** the sum of all lines, and only with `covers_all`;
  without it there is no upper bound and the entry cannot help a stock pass.
- Both are added to interest income. The 5% check passes or fails only if both ends agree;
  otherwise the result is `insufficient_data`.
- The figures count only for the exact income period they cite. In another year an approved entry
  gives `insufficient_data` until they are read again.
- A `proposed` entry can fail a stock on its `only` lines. It never helps one pass.
- Cite lines that do not overlap. The quotes must show the figures, and the address must be a `.gov`
  site. Anything else raises `ValidationError`.
