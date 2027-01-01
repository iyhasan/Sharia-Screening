# Prices and exchange rates from their official publishers

Owner's decision 2026-12-31: Yahoo Finance is removed, and figures come only from the
body that publishes them.

| Figure | Publisher | Covers | Delay |
|---|---|---|---|
| Closing price | SEC fails-to-deliver files (`sec_prices.py`) | the days a security had an undelivered trade | 2 to 6 weeks |
| Closing price at a quarter's end | SEC Form 13F data sets, reported value over shares | nearly every stock large investors hold | about 11 weeks |
| Price of insiders' own trades | SEC Form 4 (`insider_trades.py`) | days an insider bought or sold on the market | 2 business days |
| Exchange rate | Federal Reserve Board H.10 (`fed_rates.py`) | 22 currencies, daily | about a week |

The SEC does not guarantee the fails-to-deliver prices. Checked on 2026-12-31 against saved
Yahoo closes, June to December 2026: 9,278 of 9,282 were within 0.1%; two of the four others
were in a newly listed stock's first days. At 2026-09-30 the 13F price was within 0.1% for
237 of 238 stocks; SCCO differed by 1%.

Of 358 stocks whose balance sheet is dated March 2026 or later, 308 have a price on the exact
day. For the rest the newest price before the balance-sheet date is used, from whichever source has
it, and the result shows that price's own date and source (owner's decision 2026-12-31). A later
price is never used.

- At most 120 days old, the same limit as a share count. Older than that, the market cap is unknown.
- A close wins over an insider's trade of the same day.
- A Form 4 price counts only for purchases and sales (codes P and S) of common stock, when the company
  has one ticker, and when it is within a split-like move (0.81 to 1.24 times) of the nearest known
  close. The same codes cover private sales, and the form names one symbol whichever class was traded.
- If a split between the price and the share count cannot be ruled out, the market cap is unknown.
  A move of that size between the two is no split when the SEC share counts on both sides of it are within 15%.

An older price can put a company near a limit on the other side of it: a nearby day's price moved
one stock (IFF) across the 30% line.

Not available from either: today's price, and every month's or day's close over years, which
the MSCI (36 month-ends) and FTSE IdealRatings (24 months daily) market-cap averages need.

## Companies that listed after their balance sheet

There is no price on or before the balance-sheet date, so the IPO price is used with the shares outstanding when the IPO closed, both from the company's own SEC filings. See `docs/ESTIMATES.md`, section 8.
