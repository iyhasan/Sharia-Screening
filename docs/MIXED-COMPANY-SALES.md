# Prohibited sales of eleven mixed companies

Read on 2026-12-31 in each company's latest 10-K (text and XBRL), plus a search of its other SEC
filings since 2023. A few of those searches failed on the SEC's side. Amounts are in millions of US
dollars; the share is of total revenue. Nothing here is estimated. For the owner to review.

**Result:** only CVS publishes enough to decide. Disney would, if the owner rules on films.

| Company, year ended | What the filing publishes | Share | Outcome |
|---|---|---|---|
| CVS, 2025-12-31 | Insurance premiums 134,751 of 402,067: "Government 103,362", "Commercial 31,387" (31,387 + 103,362 = 134,749; 2 more outside the segment) | 33.5%; commercial alone 7.8% | **Exact.** Fails 5% even if Medicare and Medicaid plans are left out |
| Disney, 2026-10-03 | Content sales 6,735, "primarily revenue from the sale/licensing of film and episodic content in the TV/VOD and home entertainment markets and the distribution of films". The whole Entertainment segment, 45,904, also holds streaming, news, music and stage plays | 6.6% at least; 44.9% with the rest of the segment, of 102,344 | **At least.** Fails if films and series are prohibited (question 3). Alcohol is not mentioned |
| Walmart, 2026-01-31 | Grocery 285,482 (U.S.) and 64,706 (Sam's Club), both including "alcoholic and nonalcoholic beverages"; International 130,423 has no split by goods | 67.4% of 713,163 | Wider lines only. The 10-K does not say where tobacco is |
| Costco, 2026-08-30 | "Foods and Sundries (including … liquor, and tobacco)" 116,788; "Fresh Foods (including meat …)" 41,715; ancillary and other, with food courts, 61,369 | 38.5% to 72.5% of 303,154 | Wider lines only |
| Target, 2026-01-31 | Food & beverage 24,136, with beverages, deli, meat and Starbucks counters; sells "Exclusive Adult Beverage Brands" | 23.0% of 104,780 | Wider line only |
| Kroger, 2026-01-31 | Non perishable 77,569; Fresh (with meat and deli) 37,189. Neither note names alcohol or tobacco | 77.7% of 147,642 | Wider lines only |
| Starbucks, 2026-09-27 | Food 7,407.7, with "breakfast sandwiches, and lunch items". Pork and alcohol are not mentioned | 19.5% of 37,910.6 | Wider line only |
| Amazon, 2025-12-31 | Subscription services 49,619, with "digital video, audiobook, digital music". Videos sold singly are in Online stores, licensed video in Other, food in two store lines | 6.9% of 716,924 | Not a bound: the line does not hold all of it |
| Coca-Cola, 2025-12-31 | "directly entered the alcohol beverage category in numerous markets"; no amount | none | Nothing published |
| PepsiCo, 2025-12-27 | "shifted our alcoholic beverage business … to a trademark licensing model and flavor sales model"; no amount | none | Nothing published |
| McDonald's, 2025-12-31 | Menu names "Sausage McMuffin with Egg"; no sales by food | none | Nothing published |

No wider line is under 5%, so none allows a pass.

Sources: the 10-K addresses are in `mixed-company-sales.json` for CVS, Walmart, Costco, Target and Kroger, and
for the rest:
[Disney](https://www.sec.gov/Archives/edgar/data/1744489/000174448926000066/dis-20261003.htm),
[Starbucks](https://www.sec.gov/Archives/edgar/data/829224/000082922426000162/sbux-20260927.htm),
[Amazon](https://www.sec.gov/Archives/edgar/data/1018724/000101872426000004/amzn-20251231.htm),
[Coca-Cola](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/ko-20251231.htm),
[PepsiCo](https://www.sec.gov/Archives/edgar/data/77476/000007747626000007/pep-20251227.htm),
[McDonald's](https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm).

## Proposed entries

`mixed-company-sales.json` holds `prohibited_sales` for CVS, Walmart, Costco, Target and Kroger, all
`proposed`. CVS cites commercial premiums only, so its failure does not rest on question 2. The
retailers' lines have no `covers_all`: they record the evidence and stop an approval from passing
the stock on interest income alone.

## What this showed

If all eleven existing entries were approved as they stand, without figures:

- **Walmart and Amazon would be `compliant`**, with no alcohol, pork, tobacco or film sales counted.
- Kroger, Coca-Cola, PepsiCo, McDonald's, Disney, Starbucks and CVS would fail on debt or tangible
  assets. Their prohibited sales do not matter to the ruling.
- Costco and Target would stay unknown, as their interest income is not reported either.

## Open questions for the owner

1. **A failed debt or asset check while the industry is unknown.** Today the answer is "not enough
   data". (a) Keep it. (b) Answer non-compliant, as no industry finding can undo a failed check.
   (b) would settle seven of the eleven.
2. **Medicare and Medicaid plans run by a private insurer.** (a) Prohibited like other medical
   insurance (IIFA-149). (b) Not counted. CVS fails either way; other insurers may not.
3. **Films and series.** (a) All prohibited: Disney fails on income, and Amazon needs a figure it
   does not publish. (b) Only some content: no filing gives that split. (c) Allowed: they no longer
   count.
4. **Restaurant food.** (a) Only pork and alcohol sales count, which no filing gives. (b) All sales
   of a restaurant serving them count, which fails it. (c) Not counted when small.
5. **Fees for a brand used on alcohol, and flavors sold to its makers** (PepsiCo, Coca-Cola).
   (a) Prohibited income. (b) Not counted.
6. **Approving a mixed entry without figures.** (a) Allowed, as now, with a flag. (b) Not enough
   data until figures are cited, which is the safer side.
7. **A filing that never gives the amount.** (a) Stay "not enough data". (b) Accept a statement by
   the company, such as a letter from investor relations. This would need a new source rule.
