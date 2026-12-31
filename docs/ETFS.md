# Funds and ETFs

`screen_fund` and `--fund` list what a fund holds, from its own filing at the SEC, and how much
of it by weight is in stocks that pass, fail or are unknown. **They give no verdict on the fund**:
the questions at the end are the owner's.

## Where the holdings come from

- **The filing.** Form N-PORT, which US mutual funds (money market funds aside) and ETFs file, with each holding's
  name, numbers, value and percentage of net assets. The unit trusts SPY and DIA file it too;
  QQQ is an ordinary fund series now. GLD holds gold, is not an investment company and files
  none: its holdings are unknown here.
- **Which fund.** The SEC's list of fund tickers gives the series, and its filing list by series
  gives the newest report. SPY and DIA are not in that list and are found by their company number.
  A report for another series is refused.
- **How old.** The public report is of a quarter's last month and appears about two months later.
  On 2026-12-31 the newest was of 31 August for SPUS and 30 September for VOO. Every result carries
  the date. VOO is one share class of a fund; the report is for the whole fund.

## Matching a holding to a company

1. The CUSIP, or the one inside a US or Canadian ISIN.
2. A foreign ISIN alone (SPY lists Linde so): the CUSIP that VTI's or QQQ's report gives for the
   same ISIN.
3. The CUSIP's latest symbol in the SEC's last eight fails-to-deliver files (four months).
4. That symbol in the SEC's current ticker list.

A name is never used: VTI lists an old payment right as "Eli Lilly & Co". A holding stays unknown
when the symbol has since passed to another issuer, may stand for two companies, or is no longer
listed (a company bought since the report). The tickers that SPUS, HLAL and SPRE print themselves
agree with all 433 matches made for them; they are not used, since a foreign one such as `GMG` can
also be a US ticker.

## What the weights mean

- Percent of net assets, from each holding's value. `stocks`, `other_holdings` and
  `not_in_holdings` add up to 100. The last is cash and receivables less liabilities, and is
  negative when a fund owes more, for example the cash collateral of shares on loan.
- Where the filing's own percentage differs from the value, the holding is unknown and a note
  names it. SPRE's report gives two holdings worth $0.03 each as -1.41%.
- Bonds, cash funds, repos, other funds, derivatives, preferred and short positions are listed as
  what they are, not screened. The form has no mark for sukuk, so they show as `debt`.
- A derivative weighs what it has gained or lost. `derivative_notional` is what it stands for:
  TQQQ's is 262% of the fund.
- `fully_compliant` is true only when every listed holding is a stock that passed and the fund
  neither lends securities nor borrows; false when a stock failed; otherwise unknown, with the
  reasons in `not_shown_compliant`. Cash outside the holdings is reported, not judged.
- The stocks are held to this project's rules, not the fund's own. S&P's Shariah index, which
  SPUS follows, has no tangible-assets minimum, so NVIDIA passes there and fails here.

Screening takes six to ten SEC requests a stock. `max_stocks` takes the largest first, and `known`
takes rulings you already have. What was not screened counts as unknown and is numbered in
`stocks_not_screened`.

## What scholars and standards say

Read on 2026-12-31. No text found gives a share of non-compliant holdings that a fund may have.

| Source | On a fund |
|---|---|
| [AAOIFI SS 21](https://aaoifi.com/wp-content/uploads/2020/08/SS-21-Financial-Paper-Shares-and-Bonds.pdf) 3/4/7, 3/4/8 | Whoever manages money for others, funds included, applies the share rules to it, all the time it is held; where they cannot be applied, the investment is given up. 3/4/6/4 counts a fund among those who purify. No allowance for a part that fails. |
| SS 21, other clauses | Not permitted: preference shares with financial priority (2/6), short sales (3/6), lending shares (3/9), futures, options and swaps on shares (3/12 to 3/14), interest-bearing bonds, governments' included (4, 5). Investment sukuk are outside this standard. |
| [AAOIFI SS 27](https://aaoifi.com/wp-content/uploads/2020/08/SS-27-Indices.pdf) 5/2, 6/1 to 6/3 | An index may be a benchmark for a fund. Gaining from an index without owning the assets, and index options, are prohibited, for hedging too. |
| [Fiqh Academy, Res. 63](https://iifa-aifi.org/en/32438.html), Third | Buying and selling an index itself is not permitted. It does not discuss a fund that owns the shares. |
| [Fiqh Academy, Res. 87](https://iifa-aifi.org/en/32514.html) | On shares and investment units: postponed for more study. |
| [Taqi Usmani, Islamic Investment Funds](https://islamqa.org/hanafi/askimam/17550/is-it-permissable-to-have-bonds-and-shares/) | An Islamic fund may not buy, hold or sell shares of a company whose main business is unlawful. Units of a mixed fund trade only if tangible assets are the majority. |
| [Muhammad ibn Adam al-Kawthari](https://islamqa.org/?p=36559) | Mutual funds are not permitted: the investor cannot know the companies, and funds usually hold bonds. |
| [Darul Iftaa Chicago, 271235](https://islamqa.org/hanafi/darul-iftaa-chicago/271235/the-islamic-ruling-on-investing-in-s-p-500-and-mutual-funds/) | For the S&P 500, choose the Sharia-compliant version. |
| Darul Iftaa Chicago, [271261](https://islamqa.org/hanafi/darul-iftaa-chicago/271261/how-to-calculate-and-purify-haram-earnings-from-a-mutual-fund/) and [fatwa 29](https://daruliftaa.us/fatwa/29/) | **The looser view, from the same body.** A fund such as VOO is acceptable if most of it is in permissible sectors and the rest of the income is given away. A fund mostly in bonds is not. |
| [SPUS's Sharia auditor, 2026](https://www.sp-funds.com/wp-content/uploads/SPUS-Shariah-Auditors-Report-2026-SP-Funds.pdf) | The holder, not the fund, purifies. |
| S&P and Dow Jones Islamic methodologies (`RULINGS.md`: SPSH, DJIM) | They screen each company. Neither rates a fund. |

Bank Albilad's and others' time limits for selling a holding that stops complying are in
`RULINGS.md` section 11.

## Open questions for the owner

Agents do not settle these. The safer option is named for each.

1. **May a fund hold any stock that fails?** None (AAOIFI and Usmani make no allowance), or a
   minority with purification (Darul Iftaa Chicago). *Safer: none.*
2. **A holding that fails only for now.** Funds sell after a rebalance; Albilad allows 90 days.
   Should a grace period be shown? *Safer: no; it fails while it is held.*
3. **Unknown holdings.** May a fund pass with a small unknown part, such as a worthless payment
   right? *Safer: no, as for a single stock.*
4. **Interest-bearing bonds, Treasury bills, repos and conventional cash funds.** SS 21 5 prohibits
   trading interest-bearing bonds. Should any amount make `fully_compliant` false instead of
   unknown? *Safer: yes*, once sukuk can be told apart by a hand-kept, cited list.
5. **Swaps, futures and short positions** (TQQQ, UPRO). SS 21 3/6, 3/12 to 3/14 and SS 27 6/1
   prohibit them. *Safer: any amount fails.*
6. **Lending shares.** SS 21 3/9 prohibits it; VOO and QQQ do it. Does it fail the fund, or only
   taint the lending income? *Safer: it fails.*
7. **Cash at a conventional bank.** SPUS and HLAL hold about 0.3%, and the form does not say
   whether it earns interest. *Safer: report it and ask the fund; do not presume it is clean.*
8. **Purification.** Add up each stock's amount by the fund's share count, or use the fund's own
   published figure? With unknown stocks the sum is too low. *Safer: no amount until every stock's
   is known.*
9. **Preferred shares.** SS 21 2/6 speaks of issuing them. Does holding them fail? *Safer: yes.*
10. **Whose rules?** A fund certified under S&P's rules can fail here on tangible assets.
    *Safer: this project's rules, with the difference shown.*
