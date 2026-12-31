# Government sources for what a company does

Checked 2026-12-31 against 661 stocks (654 companies). The screen uses the
first two; the rest are for later.
There is no identifier shared by every agency. The best link is the EIN (US tax number): the SEC
gives it for 510 of the 654 companies; most of the rest are foreign.

| Source | What it says | Link to a stock | Access | Finding |
|---|---|---|---|---|
| SEC company data | One SIC code per company | CIK | Free | In use |
| Labor Department, Form 5500 | Industry code of the employer behind each benefit plan (`BUSINESS_CODE`) | EIN (`SPONS_DFE_EIN`) | Free monthly files, about 25 MB a year | In use since 2026-12-31. Matches 353 of 654 companies, and 51 of the 96 whose SIC code is too broad |
| FDIC BankFind | Insured banks and their holding company | Holding company's name or Fed number, not EIN | Free API, no key needed | Answers; coverage not measured. Would confirm bank owners |
| SEC investment adviser files | Registered fund managers and advisers | Not established | Free monthly files, about 5 MB | Not tried |
| TTB permits | Alcohol importers, wholesalers, distillers and wineries. Brewers and tobacco are withheld | Name (fields not seen) | Free weekly files | File address not found by script; to do by hand |
| SAM.gov | Industry codes (NAICS) of government contractors | UEI; the EIN is not public | Needs an account and key; 10 requests a day without a role | Impractical at that limit |
| USAspending | Contract recipients; NAICS endpoints | Name or UEI | Free, no key | Answers; codes describe contracts, not the whole company |
| EPA facility registry | Facilities; industry field not confirmed | Not established | Free monthly files | Not tried |
| OSHA injury data | Establishments; industry field not confirmed | Not established | Free files | The site blocks automated access; not used |
| UK Companies House | UK companies; industry field not confirmed | Company number | Free monthly file, 469 MB | Only for the UK |
| GLEIF | Legal entity identifiers; no industry seen | LEI | API | Could link parents and subsidiaries; not tried |

## What Form 5500 shows

- It separates what SIC cannot: Las Vegas Sands and MGM are casino hotels (721120, SIC 7011
  hotels), Constellation Brands makes alcohol (312140, SIC 2080 beverages).
- Among the 265 matched companies that pass the industry screen today, it points to finance for
  two: Global Payments (522300) and MSCI (523900). Both already fail on other checks.

## Limits

- The employer picks its own code. UnitedHealth's largest is 541990 (other professional
  services), not insurance. It cannot be used to clear a company.
- 127 of the 353 have more than one code, one for each plan.
- It describes the main business only: Walmart is a warehouse club or supercenter, with no word on alcohol.
- Foreign companies and those whose plan is under a subsidiary's EIN are missing.

## How the screen uses them (owner's decisions 2026-12-17 and 2026-12-31)

- A stock with no known industry never passes. A missing code, one the table does not know, or
  only a mixed one gives `insufficient_data` (`industry_unknown`).
- A Labor Department code only makes the screen stricter. A prohibited code on the company's
  largest plan excludes it. One on a smaller plan, or a finance code, adds
  `industry_needs_revenue_check`. A harmless code never lifts "not enough data".
- `scripts/build_employer_codes.py` writes `sharia_screener/data/employer_codes.json` from the
  2024 and 2025 files: employers with at least 100 plan members and a code that matters.

Effect on the 661 stocks: Humana, Las Vegas Sands, MGM, Constellation Brands and Synchrony went
from "not enough data" to not compliant. Nothing else changed.
