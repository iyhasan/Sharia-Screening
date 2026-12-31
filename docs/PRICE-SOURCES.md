# Prices and exchange rates from their official publishers

Owner's decision 2026-12-31: Yahoo Finance is to be removed, and figures may come only from
the body that publishes them. The modules below are written and tested; the screener does
not use them yet.

| Figure | Publisher | Covers | Delay |
|---|---|---|---|
| Closing price | SEC fails-to-deliver files (`sec_prices.py`) | the days a security had an undelivered trade | 2 to 6 weeks |
| Closing price at a quarter's end | SEC Form 13F data sets, reported value over shares | nearly every stock large investors hold | about 11 weeks |
| Exchange rate | Federal Reserve Board H.10 (`fed_rates.py`) | 22 currencies, daily | about a week |

The SEC does not guarantee the fails-to-deliver prices. Checked on 2026-12-31 against saved
Yahoo closes, June to December 2026: 9,278 of 9,282 were within 0.1%; two of the four others
were in a newly listed stock's first days. At 2026-09-30 the 13F price was within 0.1% for
237 of 238 stocks; SCCO differed by 1%.

Of 358 stocks whose balance sheet is dated March 2026 or later, 308 have a price on the exact
day. The rest are unknown: a nearby day's price moved one stock (IFF) across the 30% line.

Not available from either: today's price, and every month's or day's close over years, which
the MSCI (36 month-ends) and FTSE IdealRatings (24 months daily) market-cap averages need.
