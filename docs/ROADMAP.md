# Stability roadmap

As of 2026-12-16. The VC-Flow tracker (Sharia Screener Development app) is the
source of truth; record ids below point into it. If this file and the tracker
disagree, trust the tracker.

A stable release is gated on Phase 1: every input must come from filings or an
owner-approved source, and the verdict rules must follow the owner's rulings.
Three Critical features wait on owner rulings (see
[OWNER-DECISIONS.md](OWNER-DECISIONS.md)).

Companion views: the editable roadmap doc and the slide deck (links on each
epic's `links` field in the tracker).

## Where things stand

- `main` passes 129 offline tests.
- 14 bugs are fixed and in Review, waiting for owner verification.
- Live results: AAPL and MSFT end in `insufficient_data` (no reported
  non-permissible income); NVDA is compliant; GHC fails on tangible assets.

| Fix | Commit |
| --- | --- |
| An allowed phrase exempts only its own words, not the whole sector screen | 53942e9 |
| Every declared prohibited activity excludes, not only exact keywords | 8efd458 |
| Project URLs point to the real repository | 90d03d7 |
| Yahoo debt needs both parts and reads the "Current Debt" row | d8c02d4 |
| No keyword guess for non-permissible income | b95bf8b |
| Missing cash means missing deposits, not zero | 8683d75 |
| SEC zero kept; each Yahoo fallback noted in the result | 6e9236c |
| SEC facts use one annual period, no double-counted tags | a74f601 (merge) |
| yfinance NaN and network errors become clean failures | 094180f (merge) |
| Exclusion keywords match whole words only | 541875e (merge) |
| Exact threshold comparison; invalid financials rejected | d138568 (merge) |
| Sector profile from SEC submissions plus Yahoo industry | 14b31e8 (merge) |
| CLI writes Decimals without crashing | 7150036 (merge) |

## Phase 1: methodology fidelity and data integrity

Epic `6b20786fb5f5cc4695fbdc47`. Ordered so that ways a stock can wrongly come
out compliant go first.

| # | Record | Priority | Owner ruling | State | Id |
| --- | --- | --- | --- | --- | --- |
| 1 | Bug: brewers and wineries pass the sector screen | Critical | Which words to add | New | `6b20c6c1b2a8db9df80a14b7` |
| 2 | Bug: declared prohibited activities ignored unless they equal a keyword | Critical | Confirm "every entry excludes" | Review | `6b21239557747c61ea7eb658` |
| 3 | Headline verdict follows the ruling on book vs market-cap basis | Critical | Yes | Backlog | `6b20c6f4b2a8db9df80a14be` |
| 4 | Owner-reviewed industry classification for the sector screen | Critical | Yes | Backlog | `6b20c6f4b2a8db9df80a14bc` |
| 5 | Non-permissible income from reported filings | Critical | Yes | Backlog | `6b20c6f457747c61ea7eb5b4` |
| 6 | Batch screening returns insufficient data per ticker | High | No | Backlog | `6b20bd3204280d90cc572c32` |
| 7 | Bug: financial statement age is never checked | High | Maximum age | New | `6b20bd325d56a6b033f2eb14` |
| 8 | Interest-bearing debt from a complete, documented tag set | High | Yes | Backlog | `6b21239557747c61ea7eb65c` |
| 9 | Interest-bearing deposits from reported cash and securities | High | Yes | Backlog | `6b20c6f4b2a8db9df80a14c0` |
| 10 | Bug: tangible assets taken from "Net Tangible Assets" | High | Yes | New | `6b20bd325d56a6b033f2eb18` |
| 11 | Bug: an allowed phrase in the name skips the sector screen | High | Confirm Islamic-bank handling | Review | `6b21239557747c61ea7eb65a` |
| 12 | Cross-source consistency guard: currency, period, market cap | High | No | Backlog | `6b20c6f457747c61ea7eb5b6` |
| 13 | Per-rule estimation policy | High | No | Backlog | `6b20786f3df7e2e2472a1c8a` |
| 14 | Per-input provenance in every screening result | High | No | Backlog | `6b20c6f4b2a8db9df80a14c2` |
| 15 | Owner-supplied supplemental inputs with a cited source | Medium | No | Backlog | `6b212395b2a8db9df80a15b4` |
| 16 | Market cap as of the financial statement date | Medium | Yes | Backlog | `6b20786f3df7e2e2472a1c8c` |
| 17 | Bug: holdings input is not validated | Low | No | New | `6b212395b2a8db9df80a15b2` |

Started 2026-12-16 at the owner's request: #4 (agent prepares the SIC table;
the owner signs off each entry) and a new feature, **Filing-level SEC XBRL source
for class- and segment-tagged facts** (`6b227040b2a8db9df80a1954`, High). The
filing-level source reads the facts SEC's companyfacts summary drops: share counts
per class (dual-class issuers), revenue by segment (#5), and the parts of cash,
securities and debt (#8, #9).

Owner-verified reference screening cases (`6b20c6f457747c61ea7eb5b8`) and
GitHub Actions CI (`6b20786fb5f5cc4695fbdc5d`) belong to later phases but
should start alongside Phase 1.

## Phase 2: test coverage

Epic `6b20786fb5f5cc4695fbdc49`.

1. Recorded SEC and yfinance fixtures for provider tests (`6b20786fb5f5cc4695fbdc5b`)
2. Boundary tests for every ratio threshold (`6b20786f3df7e2e2472a1c8e`):
   thresholds done; purification, holdings and per-basis remain
3. Owner-verified reference screening cases (`6b20c6f457747c61ea7eb5b8`), High

## Phase 3: first public PyPI release

Epic `6b20786fb5f5cc4695fbdc4b`. Ships only after every Phase 1 Critical and
High record is owner-verified.

1. GitHub Actions CI (`6b20786fb5f5cc4695fbdc5d`), High, start early
2. Stable public result schema (`6b20bd325d56a6b033f2eb1c`) with the
   methodology version and threshold profile on every result
   (`6b20c6f4b2a8db9df80a14c4`, Medium)
3. Methodology, limitations and disclaimer documentation (`6b20c6f557747c61ea7eb5ba`), High
4. TestPyPI smoke-tested release (`6b20786fb5f5cc4695fbdc5f`) and a version scheme

## Phase 4: coverage, scale and portfolio use

Epic `6b20c6c157747c61ea7eb5b2`, after Phases 1 to 3 reach Review.

1. HTTP cache and SEC rate limiting
2. Purification for the investor's holding period (needs an owner ruling)
3. List the Sharia ETFs that hold a ticker, separate from the verdict, Medium
   (`6b227040b2a8db9df80a1956`). Context only: the engine never reads it, so an ETF
   that becomes untrustworthy cannot change a result.

## Phase 5: markets outside the US

Epic **Every market outside the US** (`6b22704057747c61ea7eb850`). Goal: screen
every market outside the US as reliably as US filers, from official structured
filings wherever they exist.

1. Coverage for 20-F/40-F filers and IFRS reporters (`6b20c6f557747c61ea7eb5be`),
   moved here from Phase 4.
2. Owner lists target markets in priority order.
3. One source per region, each with an owner-reviewed concept mapping, per-field
   currency, recorded fixtures, and `insufficient_data` for anything unmappable:
   EU and UK ESEF/IFRS XBRL (filings.xbrl.org, Companies House), Japan (EDINET),
   Canada (SEDAR+), the GCC exchanges, Malaysia and Indonesia. A licensed
   multi-market API only where no official structured source exists.

Separately, the Codebase cleanup epic (`6b20786fb5f5cc4695fbdc4d`) retires the
legacy prototype in `src/` and the one-off scripts.

## How this roadmap was made

A first draft was written on 2026-12-15 by an agent session on Claude Opus.
An independent review on Claude Fable reordered it, added 3 bugs and 2
features, and cancelled 1 duplicate.
