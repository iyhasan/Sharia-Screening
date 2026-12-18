# Industry table: owner review sheet

As of 2026-12-17 (sector coverage ruling applied). Tracker: Feature "Owner-reviewed industry classification for
the sector screen" (`6b20c6f4b2a8db9df80a14bc`); the questions below are also on
the Methodology Rule "Prohibited activity exclusion". Agents do not settle them.

The table is `sharia_screener/data/industry_classification.json`: all 444 SEC
SIC codes (SEC SIC code list, retrieved 2026-12-16) and all 145 Yahoo industry
labels (yfinance sector industries, retrieved 2026-12-16). Every entry is
`"status": "proposed"`. To sign one off, change it to `"approved"` (or change its
`classification`, `clause` or `reason` first). Now 25 SIC codes and 15 Yahoo
labels prohibited, 44 and 23 mixed, 6 and 1 `review` (weapons), the rest
permitted. Six codes (2084, 2085, 3482, 3483, 3484, 3489) come from the 1987 SIC
manual, not SEC's list, and say so in `origin`.

Companies excluded by name (card networks, and weapons cited as contributing
to genocide) are in `sharia_screener/data/excluded_companies.json`; their review
sheet is `docs/EXCLUDED-COMPANIES-REVIEW.md`.

## What the engine does today

- The sector screen looks up the SEC SIC code and each industry label (Yahoo
  label or SEC SIC description) and names every matched entry in
  `industry_matches` and in the report ("Industry table: ...").
- While entries are only proposed, the table can only make the screen
  stricter. A **prohibited** entry excludes (`prohibited_activity`). The keyword
  screen still runs, and nothing in the table lifts a keyword exclusion.
- A **mixed** entry adds `review_flags: ["industry_needs_revenue_check"]`; an
  industry the table does not know adds `["industry_unmapped"]`.
- Since 2026-12-17 (ruling "no industry never passes"), a profile whose only
  codes and labels are unmapped, or whose only classified entry is a mixed SIC
  code, ends in `insufficient_data` / `industry_unknown`. See
  `docs/INDUSTRY-SOURCES.md`. A mixed entry with a finer label is still a
  flagged pass until you rule on question 2.
- A **review** entry (SIC 3480, 3482-3489, 3760 and Yahoo "Aerospace &
  Defense") does not stop the screen: the stock screens on its ratios and
  `review_flags` gets the entry's flag, `weapons_review` (owner ruling
  2026-12-17). The keywords "weapons", "arms" and "defense" are gone. Those
  three words hit no table label except the ones that are now review entries.
- Since 2026-12-17 the keywords also catch brewers, breweries, distillers,
  distilleries, wineries, malt beverages, brandy, distilled spirits, Credit
  Services, savings institutions, and personal or business credit. "beer" and
  "wine" were left out because they would hit "alcohol-free beer".
- `approved` and `proposed` behave the same today; the status records your
  sign-off.

The "Keywords already exclude?" column says whether today's keyword screen
already excludes that label on its own. "New exclusion" rows are where the
table changes a verdict: those companies would have passed before, unless
their name, Yahoo sector (e.g. "Financial Services") or Yahoo label already hit
a keyword. The tables below are generated from the JSON file.

## Questions that need a ruling

1. **Unmapped industry.** Is an industry missing from the table a hard stop
   (`insufficient_data`) or a flagged pass? Today: `insufficient_data` (agent's
   reading of the 2026-12-17 ruling; confirm).
2. **Mixed industries.** Must a mixed industry have a measured
   prohibited-revenue figure (else `insufficient_data`), or may it pass on the
   ratio screens with a flag? Today: flagged pass. Is the mixed list right?
3. **Proposed entries in force.** Should prohibited entries exclude before you
   approve them (as now, since this only makes the screen stricter), or only
   after?
4. **Permitted overriding keywords.** Once approved, may a permitted entry lift
   a keyword hit? Example: every Yahoo "Financial Services" sector stock is
   excluded today by the keyword "financial services", including exchanges and
   data vendors. Today: no.
5. **Tobacco, conventional insurance** (firearms: ruled 2026-12-17, now review). §2/1's examples name
   alcohol, pork and riba. Confirm these three are prohibited, and under which
   clause.
6. **Clauses.** Riba-based lenders cite "§2/1, §3/4/1"; the other prohibited
   entries cite §2/1. Confirm the mapping.
7. **Finance other than banking.** Brokers, asset managers, exchanges, finance
   lessors and insurance brokers are proposed as mixed, not prohibited. Right?
   ("Credit Services" ruled 2026-12-17: prohibited. This excludes PayPal,
   which Yahoo files there, although SEC files it under 7389. Confirm.)
8. **Health plans** (SIC 6324, Yahoo "Healthcare Plans"): conventional
   insurance (prohibited) or mixed?
9. **Defense** (ruled 2026-12-17). Weapons makers are review entries, not
   excluded. Should SIC 3812 (search, detection and guidance systems; NOC,
   LHX) also be a review entry? Today it is permitted, and those companies
   get the flag from Yahoo "Aerospace & Defense".
10. **Racetracks** (SIC 7948): prohibited as betting, or mixed?
11. **Media and entertainment** (film, broadcasting, music, cinemas): mixed or
    permitted?
12. **Placeholder codes** (8880 ADRs, 8888 foreign governments, 9721, 9995
    non-operating): proposed as mixed. Should they be `insufficient_data`?
13. **Islamic banks.** A bank filed under SIC 6021 or Yahoo "Banks - Regional"
    is excluded by the table, as by today's keywords. How should an Islamic
    bank be recognised (the open question on the rule)?
14. **Permitted entries.** 375 SIC codes and 106 Yahoo labels are proposed
    permitted. They change no verdict today; approve them in bulk or review the
    file before question 4 lets them matter.

### Prohibited, §2/1

| Source | Industry | Reason | Keywords already exclude? | Ruling |
|---|---|---|---|---|
| SIC 2082 | Malt Beverages | Alcohol is named among prohibited activities. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 2084 | Wines, Brandy & Brandy Spirits (SIC manual; SEC uses 2080) | Alcohol is named among prohibited activities. | yes | ☐ approve ☐ change |
| SIC 2085 | Distilled & Blended Liquors (SIC manual; SEC uses 2080) | Alcohol is named among prohibited activities. | yes | ☐ approve ☐ change |
| SIC 2100 | Tobacco Products | Tobacco; not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 2111 | Cigarettes | Tobacco; not named in §2/1's examples, so the owner must confirm. | **no: new exclusion** | ☐ approve ☐ change |
| SIC 5180 | Wholesale-Beer, Wine & Distilled Alcoholic Beverages | Wholesale of beer, wine and distilled alcoholic beverages. | yes | ☐ approve ☐ change |
| SIC 6311 | Life Insurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 6321 | Accident & Health Insurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 6331 | Fire, Marine & Casualty Insurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 6351 | Surety Insurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 6361 | Title Insurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 6399 | Insurance Carriers, Nec | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| SIC 7948 | Services-Racing, Including Track Operation | Racetrack operators earn mainly from pari-mutuel betting (gambling). | **no: new exclusion** | ☐ approve ☐ change |
| Yahoo | Beverages - Brewers | Alcohol is named among prohibited activities. | yes (since 2026-12-17) | ☐ approve ☐ change |
| Yahoo | Beverages - Wineries & Distilleries | Alcohol is named among prohibited activities. | yes (since 2026-12-17) | ☐ approve ☐ change |
| Yahoo | Gambling | Gambling (maysir). | yes | ☐ approve ☐ change |
| Yahoo | Insurance - Diversified | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| Yahoo | Insurance - Life | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| Yahoo | Insurance - Property & Casualty | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| Yahoo | Insurance - Reinsurance | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| Yahoo | Insurance - Specialty | Conventional insurance (gharar, riba-based investment of premiums); not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |
| Yahoo | Resorts & Casinos | Casino resorts earn mainly from gambling (maysir). | yes | ☐ approve ☐ change |
| Yahoo | Tobacco | Tobacco; not named in §2/1's examples, so the owner must confirm. | yes | ☐ approve ☐ change |

### Prohibited, §2/1, §3/4/1

| Source | Industry | Reason | Keywords already exclude? | Ruling |
|---|---|---|---|---|
| SIC 6021 | National Commercial Banks | Core business is interest-based (riba) lending or deposit-taking. | yes | ☐ approve ☐ change |
| SIC 6022 | State Commercial Banks | Core business is interest-based (riba) lending or deposit-taking. | yes | ☐ approve ☐ change |
| SIC 6029 | Commercial Banks, Nec | Core business is interest-based (riba) lending or deposit-taking. | yes | ☐ approve ☐ change |
| SIC 6035 | Savings Institution, Federally Chartered | Core business is interest-based (riba) lending or deposit-taking. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 6036 | Savings Institutions, Not Federally Chartered | Core business is interest-based (riba) lending or deposit-taking. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 6111 | Federal & Federally-Sponsored Credit Agencies | Core business is interest-based (riba) lending or deposit-taking. | **no: new exclusion** | ☐ approve ☐ change |
| SIC 6141 | Personal Credit Institutions | Core business is interest-based (riba) lending or deposit-taking. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 6153 | Short-Term Business Credit Institutions | Core business is interest-based (riba) lending or deposit-taking. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 6159 | Miscellaneous Business Credit Institution | Core business is interest-based (riba) lending or deposit-taking. | yes (since 2026-12-17) | ☐ approve ☐ change |
| SIC 6162 | Mortgage Bankers & Loan Correspondents | Mortgage lending is interest-based (riba). | yes | ☐ approve ☐ change |
| SIC 6163 | Loan Brokers | Brokering interest-bearing loans. | **no: new exclusion** | ☐ approve ☐ change |
| SIC 6189 | Asset-Backed Securities | Issuers of interest-bearing asset-backed securities. | **no: new exclusion** | ☐ approve ☐ change |
| Yahoo | Credit Services | Consumer lenders, card issuers and card networks (ruling 2026-12-17). | yes (since 2026-12-17) | ☐ approve ☐ change |
| Yahoo | Banks - Diversified | Core business is interest-based (riba) lending or deposit-taking. | yes | ☐ approve ☐ change |
| Yahoo | Banks - Regional | Core business is interest-based (riba) lending or deposit-taking. | yes | ☐ approve ☐ change |
| Yahoo | Mortgage Finance | Mortgage lending is interest-based (riba). | yes | ☐ approve ☐ change |
| Yahoo | REIT - Mortgage | Mortgage REITs earn interest on loans and mortgage securities. | yes | ☐ approve ☐ change |

### Mixed (no clause until ruled; flag `industry_needs_revenue_check`)

| Source | Industry | Why a revenue check | Keywords already exclude? | Ruling |
|---|---|---|---|---|
| SIC 200 | Agricultural Prod-Livestock & Animal Specialties | Livestock farming may include swine. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 2011 | Meat Packing Plants | Meat packers often process pork. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 2013 | Sausages & Other Prepared Meat Products | Sausages and prepared meats often contain pork. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 2080 | Beverages | Includes wine and spirits makers as well as soft drinks. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 2833 | Medicinal Chemicals & Botanical Products | Cannabis producers often file under this code. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 3652 | Phonograph Records & Prerecorded Audio Tapes & Disks | Recorded music; the owner's question on entertainment media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 4512 | Air Transportation, Scheduled | Airlines sell alcohol on board. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 4832 | Radio Broadcasting Stations | Broadcast content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 4833 | Television Broadcasting Stations | Broadcast content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 4841 | Cable & Other Pay Television Services | Pay-TV content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5140 | Wholesale-Groceries & Related Products | Food distributors sell pork and alcohol lines. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5141 | Wholesale-Groceries, General Line | Food distributors sell pork and alcohol lines. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5331 | Retail-Variety Stores | General merchandisers sell alcohol, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5399 | Retail-Misc General Merchandise Stores | General merchandisers sell alcohol, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5400 | Retail-Food Stores | Food stores sell alcohol, pork, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5411 | Retail-Grocery Stores | Grocers sell alcohol, pork, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5412 | Retail-Convenience Stores | Convenience stores sell alcohol, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5810 | Retail-Eating & Drinking Places | Includes drinking places (bars); restaurants serve alcohol. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5812 | Retail-Eating Places | Restaurants serve alcohol and pork. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 5912 | Retail-Drug Stores And Proprietary Stores | Drug stores sell alcohol and tobacco. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6099 | Functions Related To Depository Banking, Nec | Depository-banking services: money transfer and check cashing as well as lending. | yes | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6172 | Finance Lessors | Finance leasing can be ijara-like or interest-based. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6199 | Finance Services | Finance services NEC: owner's question on 'financial services' as a blanket exclusion. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6200 | Security & Commodity Brokers, Dealers, Exchanges & Services | Brokers and exchanges earn fees but also margin interest. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6211 | Security Brokers, Dealers & Flotation Companies | Broker-dealers earn fees but also margin interest and underwriting of debt. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6221 | Commodity Contracts Brokers & Dealers | Commodity contracts brokers: derivatives and margin interest. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6282 | Investment Advice | Investment advisers manage conventional (interest-bearing) funds. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6324 | Hospital & Medical Service Plans | Health plans are insurance but often have large care-services businesses. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6411 | Insurance Agents, Brokers & Service | Insurance agents earn commissions on conventional insurance. | yes | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6770 | Blank Checks | Blank-check companies hold their trust in interest-bearing treasuries and have no business yet. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6798 | Real Estate Investment Trusts | REITs: rental income is permissible but mortgage REITs and casino or hotel landlords also file here. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 6799 | Investors, Nec | Investors NEC: holdings unknown. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7000 | Hotels, Rooming Houses, Camps & Other Lodging Places | Lodging serves alcohol; some casino operators file here. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7011 | Hotels & Motels | Hotels serve alcohol; casino operators (e.g. Las Vegas resorts) file here. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7320 | Services-Consumer Credit Reporting, Collection Agencies | Debt collection of interest-bearing consumer debt. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7812 | Services-Motion Picture & Video Tape Production | Film content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7822 | Services-Motion Picture & Video Tape Distribution | Film distribution; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7830 | Services-Motion Picture Theaters | Cinemas; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7900 | Services-Amusement & Recreation Services | Amusement and recreation; includes gaming operators. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 7990 | Services-Miscellaneous Amusement & Recreation | Casino and betting operators often file under this code. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 8880 | American Depositary Receipts | ADR placeholder: the underlying business is not classified. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 8888 | Foreign Governments | Foreign governments: issuers of sovereign debt, not an operating business. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 9721 | International Affairs | International affairs: not an operating business. | no | ☐ mixed ☐ prohibited ☐ permitted |
| SIC 9995 | Non-Operating Establishments | Non-operating establishments: no business to classify. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Airlines | Airlines sell alcohol on board. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Asset Management | Manages conventional (interest-bearing) funds. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Broadcasting | Broadcast content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Capital Markets | Brokers and investment banks: fees, margin interest and debt underwriting. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Conglomerates | Business mix unknown. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Discount Stores | General merchandisers sell alcohol, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Entertainment | Film, music and TV content; the owner's question on media. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Farm Products | Meat producers may process pork. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Financial Conglomerates | Mix of lending, insurance and other businesses. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Financial Data & Stock Exchanges | Exchanges and data vendors: fees, but also derivatives and clearing interest. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Food Distribution | Food distributors sell pork and alcohol lines. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Grocery Stores | Grocers sell alcohol, pork, tobacco and lottery tickets. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Healthcare Plans | Health plans are insurance but often have large care-services businesses. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Insurance Brokers | Commissions on conventional insurance. | yes | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Lodging | Hotels serve alcohol; some casino operators are labelled here. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Packaged Foods | Some packaged-food makers have pork product lines. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Pharmaceutical Retailers | Drug stores sell alcohol and tobacco. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | REIT - Diversified | Includes casino landlords. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | REIT - Hotel & Motel | Hotel landlords; hotels serve alcohol. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | REIT - Specialty | Includes casino and other specialty landlords. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Restaurants | Restaurants serve alcohol and pork. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Shell Companies | Blank-check companies hold their trust in interest-bearing treasuries. | no | ☐ mixed ☐ prohibited ☐ permitted |
| Yahoo | Travel Services | Cruise lines run bars and casinos on board. | no | ☐ mixed ☐ prohibited ☐ permitted |

### Review (flag `weapons_review`; screens on ratios; ruling 2026-12-17)

| Source | Industry | Ruling |
|---|---|---|
| SIC 3480 | Ordnance & Accessories, (No Vehicles/Guided Missiles) | ☐ approve ☐ change |
| SIC 3482 | Small Arms Ammunition (SIC manual) | ☐ approve ☐ change |
| SIC 3483 | Ammunition, Except For Small Arms (SIC manual) | ☐ approve ☐ change |
| SIC 3484 | Small Arms (SIC manual) | ☐ approve ☐ change |
| SIC 3489 | Ordnance & Accessories, NEC (SIC manual) | ☐ approve ☐ change |
| SIC 3760 | Guided Missiles & Space Vehicles & Parts | ☐ approve ☐ change |
| Yahoo | Aerospace & Defense | ☐ approve ☐ change |
