# Industry sources for the sector screen

As of 2026-12-17. Tracker: Bug "Casino or brewer passes the sector screen when
Yahoo gives no industry" (`6b231320b2a8db9df80a1b58`).

Owner ruling (2026-12-17): a stock with no industry never passes the sector
screen. Use every reliable source to find one first.

## What the engine does

The sector screen runs on the profile alone, before the financials are fetched.
In order:

1. **Prohibited.** A declared activity, a prohibited table entry or a keyword
   hit gives `non_compliant` / `prohibited_activity`. Missing financials do not
   change this.
2. **Industry unknown.** If no source gave an industry the table knows, the
   result is `insufficient_data`, reason `industry_unknown`, `missing_inputs:
   ["industry"]`, citing §2/1, §3/4/1. That covers three cases:
   - no SIC code and no label;
   - only codes or labels that are not in the table (`unmapped`);
   - only a **mixed SIC code**, such as 7011 Hotels & Motels (hotels and
     casino resorts), 2080 Beverages (soft drinks and brewers) or 6221
     (commodity trusts). SIC is too coarse to tell these apart, so a finer
     label (Yahoo) must answer.
3. Otherwise the ratio screens run. A mixed entry still only adds
   `industry_needs_revenue_check`, as before; that waits on the owner's ruling on
   mixed industries.

**Why `insufficient_data`.** PRD §3.5 says missing required data halts the
evaluation with `insufficient_data`, and the methodology rule "Missing data is
a hard stop" says the same. The status enum has no fourth value. The reason
code `industry_unknown` says the sector screen is what failed. `non_compliant`
would claim a verdict the data does not support.

**Agent's reading, for the owner to confirm.** Treating an unmapped label and a
lone mixed SIC code as "no industry" goes beyond the ruling's literal words.
It answers question 1 on the review sheet (unmapped: hard stop) in the strict
direction. Before this change, an unmapped label was a flagged pass.

Every `industry_matches` entry names in `from` the source that supplied it,
e.g. `SEC submissions (sic, sicDescription)` or `Yahoo Finance (industry)`. The
report prints it, e.g. `Resorts & Casinos -> prohibited (§2/1) [proposed] from
Yahoo Finance (industry)`. Local JSON profiles say `from profile`.

## Sources evaluated

| Source | Free | Stable | Reliable for the industry | Used |
|---|---|---|---|---|
| SEC submissions `sic` / `sicDescription` | yes | yes (official API) | yes, but coarse: one 4-digit code per registrant, chosen by SEC staff | **yes**, used alongside Yahoo, and on its own when Yahoo has no industry |
| Yahoo `industry` | yes | unofficial API | yes, finer than SIC (it separates "Resorts & Casinos" from "Lodging") | **yes** |
| Yahoo `industryDisp`, `industryKey` | yes | as above | same taxonomy as `industry` | **yes**, fallback when `industry` is empty; the key `resorts-casinos` matches the table label |
| SIC in the EDGAR filing header (`.hdr.sgml` `ASSIGNED-SIC`) | yes | yes | same value as submissions | **no**: 41 of 41 sampled filings had the same SIC as submissions. The 2 companies without a submissions SIC had no periodic filing, so they had no header either. It adds a request and no information. |
| 10-K Item 1 / Yahoo `longBusinessSummary` keywords | yes | 10-K yes; summary unofficial | no: free text, so negation, history and segments mislead it | **no**. At most a review flag, never a classification. Proposed as a separate feature. |
| OpenFIGI mapping API | yes (key optional) | yes | none: it returns `marketSector` ("Equity") and `securityType`, not the industry | no |
| Wikidata `P452` (industry) | yes | yes | no: community-edited, uneven coverage, no ticker key | no |
| Nasdaq screener (`api.nasdaq.com`) | yes | no: undocumented, blocks non-browser clients | fair | no |
| Exchange symbol directories (`nasdaqlisted.txt`, `otherlisted.txt`) | yes | yes | no industry field; only an ETF flag | no |

## Live check (2026-12-17)

Run with `SEC_USER_AGENT` set, from branch `fix/sector-industry-unknown`.

- TAP: excluded (SIC 2082 and Yahoo "Beverages - Brewers", both prohibited).
- LVS, WYNN: excluded by Yahoo "Resorts & Casinos", before any financials.
- MO: excluded (SIC 2111, Yahoo "Tobacco").
- KO: no longer excluded by "Non-Alcoholic". It now fails on its ratios
  (`debt_ratio_exceeded`, `tangible_assets_below_threshold`).
- PEP, AAPL: `insufficient_data`, because `non_permissible_income` is missing
  (a separate rule). The industry is known.
- With Yahoo's industry blanked:
  - LVS, WYNN, STZ and KO give `insufficient_data` / `industry_unknown` (SIC
    7011 or 2080, mixed). Before this change, LVS passed the sector screen.
  - TAP is still excluded (SIC 2082).
  - NVDA passes on SIC 3674 (permitted).
- Real cases where Yahoo has no industry: GLD, IBIT and GBTC (Yahoo
  `quoteType` ETF, every industry field empty; SEC SIC 6221, mixed). All three
  now give `industry_unknown`.
