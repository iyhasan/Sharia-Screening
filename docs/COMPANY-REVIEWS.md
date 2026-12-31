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
| `mixed` | Industry unknown | Screened, with `industry_needs_revenue_check` |
| `permitted` | Industry unknown | Screened |
| `review` (needs `flag`) | The flag only | The flag only |

- A review never lifts another exclusion.
- A prohibited entry matches by CIK or ticker. Any other needs the CIK, because tickers are reused.
- The result's `industry_matches` and report show the review with its sources.
- Every entry is checked before the first screen. A missing or misspelt field raises
  `ValidationError`.
- An approved entry can turn "unknown" into a pass. That judgment is yours, not the package's.
