# What single companies do: owner review sheet

File: `sharia_screener/data/company_industries.json`, 112 companies, every entry `proposed` as of 2026-12-31.

The SEC gives each company one industry code, and some codes are too broad: 6798 covers warehouse owners and casino landlords alike. For these companies the annual report was read instead. "Result" is what the stock gets once its entry is approved. To approve an entry, set its `status` to `approved`; to reject one, delete it.

## Questions for you

1. **Banks, brokers, fund managers, exchanges and rating agencies** are all listed as not allowed, as the site treats the whole financial sector today. Exchanges and rating agencies earn fees, not interest, so this is the stricter reading.
2. **Health insurers** (UNH, ELV, CNC, HUM) are listed as not allowed, because most of their revenue is conventional insurance premiums. CI and CVS are only partly insurers and are listed as partly allowed.
3. **VICI** is a landlord, but most of its properties are casinos: listed as not allowed. **O** (Realty Income) gets about 3% of its rent from gambling properties: listed as partly allowed.
4. **FMX** bottles Coca-Cola and runs shops that sell beer: listed as partly allowed. **EFX** sells credit data, much of it to lenders: listed as partly allowed.

## Not allowed

These are excluded already, before you approve them.

### Alcohol

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| ABEV | AMBEV S.A. | Makes alcoholic drinks | "According to our estimates, in 2025 we were the market leader of the Brazilian market in terms of beer sales volumes, mainly through our three major families of brands: Skol , Brahma and Antarctica ." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1565025/000129281426000640/abevform20f_2025.htm) | Not compliant |
| DEO | DIAGEO PLC | Makes alcoholic drinks | "We have adequate capacity to meet our current needs, and, in the beer and spirit categories, we have undertaken activities to increase our production capacity to address our anticipated future demand." [Form 20-F for the year ended 2026-06-30](https://www.sec.gov/Archives/edgar/data/835403/000162828026057529/deo-20260630.htm) | Not compliant |
| STZ | CONSTELLATION BRANDS, INC. | Makes alcoholic drinks | "BUSINESS INTRODUCTION We are an international producer and marketer of beer, wine, and spirits with operations in the U.S., Mexico, New Zealand, and Italy with powerful, consumer-connected, high-quality brands like Modelo Especial, Corona Extra, Pacifico, Victoria, Kim Crawford, Ruffino, The Prisoner Wine Company, Robert Mondavi Winery, Mi CAMPO, and High West." [Form 10-K for the year ended 2026-02-28](https://www.sec.gov/Archives/edgar/data/16918/000001691826000011/stz-20260228.htm) | Not compliant |

### Asset management

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| AMP | AMERIPRISE FINANCIAL INC | Manages conventional funds, including credit | "We also earn revenue and income through other sources, including the following: • We earn net investment income on owned assets from Ameriprise Certificate Company (“ACC”) and Ameriprise Bank, both wholly owned subsidiaries of Ameriprise." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/820027/000082002726000011/amp-20251231.htm) | Not compliant |
| APO | Apollo Global Management, Inc. | Manages conventional funds, including credit | "Our Businesses Asset Management Our Asset Management segment focuses on credit and equity investing strategies." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1858681/000185868126000013/apo-20251231.htm) | Not compliant |
| ARES | Ares Management Corp | Manages conventional funds, including credit | "The Credit Group provides solutions for investors seeking to access a wide range of credit assets, including liquid credit, alternative credit and direct lending products." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1176948/000162828026011413/ares-20251231.htm) | Not compliant |
| BAM | Brookfield Asset Management Ltd. | Manages conventional funds, including credit | "• We seek to provide flexible, specialized capital solutions to borrowers and deliver attractive risk-adjusted returns to our clients across a range of debt strategies, focusing on private credit and direct lending in areas in which we possess differentiated investment and operational capabilities." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1937926/000162828026013098/bam-20251231.htm) | Not compliant |
| BLK | BlackRock, Inc. | Manages conventional funds, including credit | "Fixed income represented 25% of long-term AUM and 22% of long-term base fees and securities lending revenue for 2025. 6 Multi-Asset BlackRock manages a variety of multi-asset funds and bespoke mandates for a diversified client base that leverages the Company's broad investment expertise in global equities, bonds, and private markets, and the Company's extensive risk management capabilities." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/2012383/000119312526071966/blk-20251231.htm) | Not compliant |
| BN | Brookfield Corp Ltd. | Manages conventional funds and owns a conventional insurance business | No short passage found; [Form 40-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1001085/000100108526000006/bn-20251231.htm) | Not compliant |
| BX | Blackstone Inc. | Manages conventional funds, including credit | "Blackstone is the world’s largest alternative asset manager. We seek to deliver compelling returns for institutional and individual investors by strengthening the companies and assets in which we invest." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1393818/000119312526082531/d48618d10k.htm) | Not compliant |
| KKR | KKR & Co. Inc. | Manages conventional funds, including credit | "BUSINESS Overview KKR is a leading global investment firm that offers alternative asset management as well as capital markets and insurance solutions." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1404912/000140491226000007/kkr-20251231.htm) | Not compliant |
| OWL | BLUE OWL CAPITAL INC. | Manages conventional funds, including credit | "Our investment capabilities also span the alternative credit and asset-based finance markets, allowing us to harness the power of our collective insights and provide innovative capital structure solutions for our borrowers and partners." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1823945/000182394526000009/owl-20251231.htm) | Not compliant |
| TPG | TPG Inc. | Manages conventional funds, including credit | "Organization TPG Inc., along with its consolidated subsidiaries (collectively “TPG,” or the “Company”) is a leading global alternative asset manager on behalf of third-party investors under the “TPG” brand name." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1880661/000188066126000011/tpg-20251231.htm) | Not compliant |
| TROW | PRICE T ROWE GROUP INC | Manages conventional funds, including credit | "we provide investment solutions and a broad range of equity, fixed income, multi-asset, and alternatives capabilities to individuals, advisors, institutions, and retirement plan sponsors." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1113169/000162828026008002/trow-20251231.htm) | Not compliant |

### Brokerage banking

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| GS | GOLDMAN SACHS GROUP INC | Broker or investment bank earning interest on margin loans and deposits | "Our private banking and lending activities include issuing loans to our wealth management clients." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/886982/000088698226000091/gs-20251231.htm) | Not compliant |
| HOOD | Robinhood Markets, Inc. | Broker or investment bank earning interest on margin loans and deposits | "Net Interest Revenues Net interest revenues consist of interest revenues less interest expenses." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1783879/000178387926000023/hood-20251231.htm) | Not compliant |
| IBKR | Interactive Brokers Group, Inc. | Broker or investment bank earning interest on margin loans and deposits | "We continue to offer among the lowest rates in the industry on margin lending, and we believe our low rates are an important feature that attracts customers to our platform." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1381197/000138119726000062/ibkr-20251231.htm) | Not compliant |
| LPLA | LPL Financial Holdings Inc. | Broker or investment bank earning interest on margin loans and deposits | "Our Financial Model Our overall financial performance is a function of the following: • Our revenue stems from diverse sources, including advisor-generated advisory fees and commission revenue, as well as other asset-based fees from product sponsors, recordkeeping, networking services, client cash balances, service and fee revenue, transaction revenue and revenue for other ancillary services that we provide." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1397911/000162828026010705/lpla-20251231.htm) | Not compliant |
| MS | MORGAN STANLEY | Broker or investment bank earning interest on margin loans and deposits | "Wealth Management business segment, Interest income is driven by assets held including Investment securities, Loans and margin loans. Interest expense is driven by Deposits and other funding." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/895421/000089542126000086/ms-20251231.htm) | Not compliant |
| NMR | NOMURA HOLDINGS INC | Broker or investment bank earning interest on margin loans and deposits | "Short-term secured margin loans include margin loans provided to clients in connection with securities brokerage activities provided by Nomura’s Wealth Management Division." [Form 20-F for the year ended 2026-03-31](https://www.sec.gov/Archives/edgar/data/1163653/000119312526277134/d116282d20f.htm) | Not compliant |
| RJF | RAYMOND JAMES FINANCIAL INC | Broker or investment bank earning interest on margin loans and deposits | "The Bank segment generates net interest income principally through the interest income earned on loans and an investment portfolio of available-for-sale securities, which is offset by the interest expense it pays on client deposits and on its borrowings." [Form 10-K for the year ended 2026-09-30](https://www.sec.gov/Archives/edgar/data/720005/000072000526000086/rjf-20260930.htm) | Not compliant |
| SCHW | SCHWAB CHARLES CORP | Broker or investment bank earning interest on margin loans and deposits | "The bank deposit account fee revenue that we earn related to the 2023 IDA agreement may be less - 11 - THE CHARLES SCHWAB CORPORATION than the net interest revenue that we could have earned if the deposit balances were used to extend margin loans or swept to our banking subsidiaries rather than the TD Depository Institutions." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/316709/000031670926000009/schw-20251231.htm) | Not compliant |

### Consumer lending

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| NU | Nu Holdings Ltd. | Lends to consumers at interest | "Part of our total revenue consists of interest income on credit card receivables (revolving and refinanced credit card balances) and loans, which is calculated using the effective interest method, which allocates basic interest rate and direct and incremental fees and costs over the expected lives of the assets." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1691493/000129281426002166/nuform20f_2025.htm) | Not compliant |
| SYF | Synchrony Financial | Lends to consumers at interest | "Substantially all of our revenue is generated from the credit products we provide to customers of our partners pursuant to program agreements we enter into with our partners." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1601712/000160171226000006/syf-20251231.htm) | Not compliant |

### Exchange or data

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| CBOE | Cboe Global Markets, Inc. | Exchange, clearing or credit-rating business serving conventional finance | "The key sources of these revenues are proprietary products, including our flagship products SPX options and VIX options and futures, our derivatives markets, and U.S." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1374310/000162828026010013/cboe-20251231.htm) | Not compliant |
| CME | CME GROUP INC. | Exchange, clearing or credit-rating business serving conventional finance | "We offer exchange-traded futures and options contracts as well as cleared-only interest rate swap contracts and event contracts." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1156375/000115637526000009/cme-20251231.htm) | Not compliant |
| COIN | Coinbase Global, Inc. | Exchange, clearing or credit-rating business serving conventional finance | "We originate secured commercial loans in certain states in the United States." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1679788/000167978826000015/coin-20251231.htm) | Not compliant |
| ICE | Intercontinental Exchange, Inc. | Exchange, clearing or credit-rating business serving conventional finance | "Our Mortgage Technology segment generated revenues of $2.1 billion in 2025 and accounted for 21% of our consolidated revenues, less transaction-based expenses." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1571949/000157194926000004/ice-20251231.htm) | Not compliant |
| MCO | MOODYS CORP /DE/ | Exchange, clearing or credit-rating business serving conventional finance | "There is price competition in the credit rating, research, and credit risk management segments, as well as in the segment for research, business intelligence and analytical services offered by MA." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1059556/000162828026009136/mco-20251231.htm) | Not compliant |
| MSCI | MSCI Inc. | Exchange, clearing or credit-rating business serving conventional finance | "design and manage indexed financial products such as exchange-traded funds (“ETFs”); and prepare regulatory and client reports." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1408198/000140819826000011/msci-20251231.htm) | Not compliant |
| NDAQ | NASDAQ, INC. | Exchange, clearing or credit-rating business serving conventional finance | "5 Market Services Our Market Services segment includes our equity derivative trading and clearing, cash equity trading, fixed income, currency and commodities trading." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1120193/000162828026007703/ndaq-20251231.htm) | Not compliant |
| SPGI | S&P Global Inc. | Exchange, clearing or credit-rating business serving conventional finance | "Non-subscription / Transaction revenue Transaction revenue at our Ratings segment primarily includes fees associated with: • ratings related to new issuance of corporate and government debt instruments; as well as structured finance instruments; and • bank loan ratings." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/64040/000006404026000013/spgi-20251231.htm) | Not compliant |
| TW | Tradeweb Markets Inc. | Exchange, clearing or credit-rating business serving conventional finance | "credit remains one of our biggest areas of focus and we believe we are well positioned across our client channels, with a long runway for growth and ample opportunity to innovate alongside our clients." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1758730/000175873026000015/tw-20251231.htm) | Not compliant |

### Gambling

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| LVS | LAS VEGAS SANDS CORP | Runs casinos | "After allocation to the other revenue types for products and services provided to patrons as part of a wagering contract, the residual amount is recorded to casino revenue as soon as the wager is settled." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1300514/000130051426000013/lvs-20251231.htm) | Not compliant |
| MGM | MGM Resorts International | Runs casinos | "As of December 31, 2025, the Company’s domestic casino resorts include the following integrated casino, hotel and entertainment resorts in Las Vegas, Nevada: Aria (including Vdara), Bellagio, The Cosmopolitan of Las Vegas (“The Cosmopolitan”), MGM Grand Las Vegas (including The Signature), Mandalay Bay (including W Las Vegas and Four Seasons), Luxor, New York-New York, Park MGM (including The Reserve at Park MGM), an" [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/789570/000078957026000018/mgm-20251231.htm) | Not compliant |

### Gambling landlord

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| VICI | VICI PROPERTIES INC. | Most of its properties are casinos let to gambling operators | "As of December 31, 2025, we own 93 experiential assets across a geographically diverse portfolio consisting of 54 gaming properties and 39 other experiential properties across the United States and Canada, including Caesars Palace Las Vegas, MGM Grand and the Venetian Resort Las Vegas (the “Venetian Resort”)." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1705696/000170569626000034/vici-20251231.htm) | Not compliant |

### Health insurance

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| CNC | CENTENE CORP | Most of its revenue is health-insurance premiums | "As the nation's largest managed care company focused on underserved populations, Centene is committed to helping people live healthier lives." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1071739/000107173926000049/cnc-20251231.htm) | Not compliant |
| ELV | Elevance Health, Inc. | Most of its revenue is health-insurance premiums | "Seasonality Within our Health Benefits segment, premium revenues for our commercial business are generally not seasonal, and our benefit costs rise as members satisfy their deductibles and out-of-pocket maximums over the course of the year." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1156039/000115603926000013/elv-20251231.htm) | Not compliant |
| HUM | HUMANA INC | Most of its revenue is health-insurance premiums | "These 7 Florida contracts accounted for premiums revenue of approximately $17.8 billion, which represented approximately 20% of our individual Medicare Advantage premiums revenue, or 14% of our consolidated premiums and services revenue for the year ended December 31, 2025." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/49071/000004907126000009/hum-20251231.htm) | Not compliant |
| UNH | UNITEDHEALTH GROUP INC | Most of its revenue is health-insurance premiums | "As a percentage of the Company’s total consolidated revenues, premium revenues from CMS were 44 %, 40 % and 40 % for the years ended December 31, 2025, 2024 and 2023, respectively, most of which were generated by UnitedHealthcare Medicare & Retirement and included in the UnitedHealthcare segment." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/731766/000073176626000062/unh-20251231.htm) | Not compliant |

### Insurance broker

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| AJG | Arthur J. Gallagher & Co. | Earns commissions on conventional insurance | "Domestic Retail Insurance Brokerage Operations Our retail insurance brokerage operations accounted for 75% of our brokerage segment revenues in 2025." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/354190/000162828026008662/ajg-20251231.htm) | Not compliant |
| AON | Aon plc | Earns commissions on conventional insurance | "Revenue and Compensation Our business generates revenues primarily through commissions, compensation from insurance and reinsurance companies for services we provide to them, and fees from customers." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/315293/000162828026008116/aon-20251231.htm) | Not compliant |
| BRO | BROWN & BROWN, INC. | Earns commissions on conventional insurance | "Revenue Recognition The Company earns commissions paid by insurance carriers for the binding of insurance coverage." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/79282/000119312526046984/bro-20251231.htm) | Not compliant |
| MRSH | MARSH & MCLENNAN COMPANIES, INC. | Earns commissions on conventional insurance | "A significant portion of the Company's Risk and Insurance Services revenue is commission revenue for brokerage arrangements recognized at a point in time on the effective date of the underlying policy." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/62709/000006270926000022/mrsh-20251231.htm) | Not compliant |
| WTW | WILLIS TOWERS WATSON PLC | Earns commissions on conventional insurance | "Our aerospace business provides insurance broking, risk management services, contractual and technical advisory expertise to aerospace clients globally, including the world’s leading airlines, aircraft manufacturers, air cargo handlers and other airport and general aviation companies." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1140536/000119312526069307/wtw-20251231.htm) | Not compliant |

### Mortgage lending

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| AGNC | AGNC Investment Corp. | Its income is interest on mortgage securities | "We invest primarily in Agency residential mortgage-backed securities ("Agency RMBS") on a leveraged basis." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1423689/000142368926000043/agnc-20251231.htm) | Not compliant |

### Payments and lending

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| PYPL | PayPal Holdings, Inc. | Card and online payments, and loans to consumers and merchants at interest | "consumer loans originated under our revolving credit products (PayPal Credit) and our installment credit products (which we also refer to as our buy now, pay later (“BNPL”) products), and merchant receivables originated under our PayPal Working Capital (“PPWC”) product and PayPal Business Loan (“PPBL”) product." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1633917/000163391726000024/pypl-20251231.htm) | Not compliant |

## Partly allowed

Until approved they show "not enough data". Approved, the ratios decide and the result carries the note that part of the income needs checking (`industry_needs_revenue_check`).

### Airline

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| DAL | DELTA AIR LINES, INC. | Passenger airline; sells alcohol on board | "Airline Segment Our airline segment is managed as a single business unit that provides scheduled air transportation for passengers and cargo throughout the U.S. and around the world and includes our loyalty program, as well as other ancillary businesses." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/27904/000002790426000013/dal-20251231.htm) | Not enough data |
| LUV | SOUTHWEST AIRLINES CO | Passenger airline; sells alcohol on board | "(the “Company” or “Southwest”) operates Southwest Airlines, a major passenger airline that provides scheduled air transportation in the United States and near-international markets." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/92380/000009238026000004/luv-20251231.htm) | Compliant |
| RYAAY | RYANAIR HOLDINGS PLC | Passenger airline; sells alcohol on board | "the in-flight sale of beverages, food, duty-free and merchandise. Ryanair primarily markets car hire, travel insurance and accommodation services through its website and mobile app." [Form 20-F for the year ended 2026-03-31](https://www.sec.gov/Archives/edgar/data/1038683/000110465926076131/tmb-20260331x20f.htm) | Not enough data |
| UAL | United Airlines Holdings, Inc. | Passenger airline; sells alcohol on board | "The Company sells airline tickets and ancillary products through a wide range of distribution channels, including direct channels such as the Company's website at www.united.com and the Company's mobile app, as well as traditional travel agencies, online travel agencies ("OTAs") and other intermediaries." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/100517/000010051726000023/ual-20251231.htm) | Not compliant |

### Bitcoin holding

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| MSTR, STRK | Strategy Inc | Holds bitcoin, partly bought with debt; also sells software | "Business Our Company Strategy is the world's first and largest Bitcoin Treasury Company." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1050446/000105044626000020/mstr-20251231.htm) | Not compliant |

### Credit data

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| EFX | EQUIFAX INC | Sells data on consumers and businesses, much of it to lenders | "We have a large and diversified group of clients, including financial institutions, corporations, government agencies and individuals." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/33185/000003318526000010/efx-20251231.htm) | Not compliant |

### Food distribution

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| PFGC | Performance Food Group Co | Delivers food to restaurants; sells pork, and some alcohol or tobacco | "We also sell disposables, cleaning and kitchen supplies, and related products used by our customers, as well as cigarettes and alternative nicotine products." [Form 10-K for the year ended 2026-06-27](https://www.sec.gov/Archives/edgar/data/1618673/000119312526346886/pfgc-20260627.htm) | Not compliant |
| SYY | SYSCO CORP | Delivers food to restaurants; sells pork, and some alcohol or tobacco | "A comparison of the sales mix in the principal product categories during the last three years is presented below: Principal product categories 2026 2025 2024 Fresh and frozen meats 20 % 19 % 18 % Canned and dry products 18 18 19 Frozen fruits, vegetables, bakery and other 15 15 15 Dairy products 10 11 10 Poultry 9 10 10 Fresh produce 8 8 9 Paper and disposables 7 7 7 Beverage products 4 4 4 Seafood 4 3 4 Equipment an" [Form 10-K for the year ended 2026-06-27](https://www.sec.gov/Archives/edgar/data/96021/000009602126000033/syy-20260627.htm) | Not enough data |
| USFD | US Foods Holding Corp. | Delivers food to restaurants; sells pork, and some alcohol or tobacco | "Fiscal Years 2025 2024 2023 (in millions) Meats and seafood $ 13,974 $ 12,930 $ 11,953 Dry grocery products 6,685 6,624 6,407 Refrigerated and frozen grocery products 6,635 6,423 6,053 Dairy 4,214 4,036 3,727 Equipment, disposables and supplies 3,631 3,567 3,571 Beverage products 2,338 2,161 1,971 Produce 1,947 2,136 1,915 Total Net sales $ 39,424 $ 37,877 $ 35,597 We have registered the trademarks US Foods ® , Food " [Form 10-K for the year ended 2025-12-27](https://www.sec.gov/Archives/edgar/data/1665918/000166591826000008/usfd-20251227.htm) | Not compliant |

### Health insurance part

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| CI | Cigna Group | Health services and pharmacy business that also sells health insurance | "U.S. Healthcare provides medical plans and other benefits and solutions for insured and self-insured clients as well as for individual and family plan customers." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1739940/000173994026000006/ci-20251231.htm) | Not compliant |
| CVS | CVS HEALTH Corp | Health services and pharmacy business that also sells health insurance | "The Company refers to insurance products (where it assumes all or a majority of the risk for medical and dental care costs) as “Insured” and administrative services contract products (where the plan sponsor assumes all or a majority of the risk of medical and dental care costs) as “ASC.” Health …" [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/64803/000006480326000010/cvs-20251231.htm) | Not compliant |

### Hotel

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| HLT | Hilton Worldwide Holdings Inc. | Hotels; serve alcohol, and some have casinos | "We also manage hotels with casino gaming operations as part of or adjacent to the hotels, which are typically managed and operated by third parties." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1585689/000158568926000007/hlt-20251231.htm) | Not compliant |
| HTHT | H World Group Ltd | Hotels; serve alcohol, and some have casinos | "We are a leading, fast-growing multi-brand hotel group with international operations." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1483994/000110465926048058/htht-20251231x20f.htm) | Not enough data |
| IHG | INTERCONTINENTAL HOTELS GROUP PLC /NEW/ | Hotels; serve alcohol, and some have casinos | "Total gross revenue comprises: – Total rooms revenue from franchised hotels; – Total hotel revenue from managed and exclusive partner hotels including food and beverage, meetings and other revenues, reflecting the value driven by IHG and the base upon which fees are typically earned; and – Total hotel revenue from owned & leased hotels." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/858446/000085844626000010/ihg-20251231.htm) | Not compliant |
| MAR | MARRIOTT INTERNATIONAL INC /MD/ | Hotels; serve alcohol, and some have casinos | "Overview We are a worldwide franchisor, operator, and licensor of hotel, residential, timeshare, and other lodging properties under a portfolio of compelling brands at different price and service points." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1048286/000104828626000007/mar-20251231.htm) | Not compliant |

### Meat

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| JBS | JBS N.V. | Meat producer with a pork business | "Our North American beef and pork businesses are indirectly influenced by fluctuations in the prices of feed ingredients since we do not keep or raise our own cattle and we raise only about 25% of our hogs." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1791942/000121390026034213/ea0282342-20f_jbsnv.htm) | Not compliant |

### Media

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| CMCSA | COMCAST CORP | Film, television, music or live events | "Note 2: Segment Information We are a global media and technology company with five segments: Residential Connectivity & Platforms, Business Services Connectivity, Media, Studios and Theme Parks." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1166691/000162828026004994/cmcsa-20251231.htm) | Not compliant |
| CHTR | CHARTER COMMUNICATIONS, INC. /MO/ | Internet, phone and cable television | "We are a leading broadband connectivity company with services available to 58 million homes and small to large businesses across 41 states through our Spectrum ® brand." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1091667/000109166726000017/chtr-20251231.htm) | Not compliant |
| DIS | Walt Disney Co | Film, television, music or live events | "The Walt Disney Company, together with the subsidiaries through which businesses are conducted (the Company), is a diversified worldwide entertainment company with operations in three segments: Entertainment, Sports and Experiences." [Form 10-K for the year ended 2026-10-03](https://www.sec.gov/Archives/edgar/data/1744489/000174448926000066/dis-20261003.htm) | Not compliant |
| FOX, FOXA | Fox Corp | Film, television, music or live events | "We have long been a leader in news, sports and entertainment programming, and we believe that building on our leading market positions is essential to our success." [Form 10-K for the year ended 2026-06-30](https://www.sec.gov/Archives/edgar/data/1754301/000162828026053960/fox-20260630.htm) | Not compliant |
| FWONA, FWONK | Liberty Media Corp | Film, television, music or live events | "General Development of Business Liberty Media Corporation (“Liberty”, the “Company”, “we”, “us” and “our”), through its subsidiaries, is primarily engaged in the motorsport and live entertainment industries with events held worldwide and operations primarily headquartered in the United Kingdom (“U.K.”) and Spain." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1560385/000110465926020653/lmca-20251231x10k.htm) | Not compliant |
| LYV | Live Nation Entertainment, Inc. | Film, television, music or live events | "Our Company We believe that we are the largest live entertainment company in the world, connecting over 805 million fans across all of our concerts and ticketing platforms in 55 countries during 2025." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1335258/000133525826000009/lyv-20251231.htm) | Not compliant |
| RCI | ROGERS COMMUNICATIONS INC | Internet, phone and cable television | No short passage found; [Form 40-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/733099/000073309926000009/rci-20251231.htm) | Not compliant |
| SKYD | Skydance Corp | Film, television, music or live events | "Overview We are a global media and entertainment company with a portfolio that includes Paramount Pictures, Paramount Television, CBS, CBS News, CBS Sports, Nickelodeon, MTV, BET, Comedy Central, Showtime, Paramount+, Pluto TV and Skydance Media, LLC’s (“Skydance”) animation, interactive/games and sports divisions." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/2041610/000204161026000011/psky-20251231.htm) | Not enough data |
| SPOT | Spotify Technology S.A. | Film, television, music or live events | "The principal activity of the Company and its subsidiaries (collectively, the “Group,” “we,” “us,” or “our”) is audio streaming." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1639920/000162828026006874/ck0001639920-20251231.htm) | Not compliant |
| TKO | TKO Group Holdings, Inc. | Film, television, music or live events | "We combine premier intellectual property ownership (UFC, WWE, PBR) with extensive capabilities in media rights distribution (IMG) and premium hospitality experiences (On Location), allowing us to maximize value across our assets and provide premier services to global rights holders and strategic partners." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1973266/000119312526071651/tko-20251231.htm) | Not compliant |
| WMG | Warner Music Group Corp. | Film, television, music or live events | "We adapted to streaming faster than other major music entertainment companies and, in 2016, were the first such company to report that streaming was the largest source of our recorded music revenue." [Form 10-K for the year ended 2026-09-30](https://www.sec.gov/Archives/edgar/data/1319161/000131916126000042/wmg-20260930.htm) | Not compliant |

### Metals and lending

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| GOLD | Gold.com, Inc. | Trades precious metals and also lends against them at interest | "Secured Lending The Company operates its Secured Lending segment through its wholly-owned subsidiary, Collateral Finance Corporation, LLC, including its wholly-owned subsidiary, CFC Alternative Investments (“CAI”) (collectively “CFC”)." [Form 10-K for the year ended 2026-06-30](https://www.sec.gov/Archives/edgar/data/1591588/000119312526386799/gold-20260630.htm) | Not enough data |

### Property with gambling

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| O | REALTY INCOME CORP | Rents out shops and other property, some of it to a casino | "In recent years, this has included greater investment activity in property types such as data centers, gaming, and industrial real estate." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/726728/000072672826000011/o-20251231.htm) | Not compliant |

### Restaurant

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| DRI | DARDEN RESTAURANTS INC | Restaurants; may serve alcohol or pork | "During fiscal 2026, 10.0 percent of our sales were attributable to the sale of alcoholic beverages." [Form 10-K for the year ended 2026-05-31](https://www.sec.gov/Archives/edgar/data/940944/000094094426000025/dri-20260531.htm) | Not compliant |
| MCD | MCDONALDS CORP | Restaurants; may serve alcohol or pork | "The Company franchises and owns and operates McDonald’s restaurants, which serve a locally relevant menu of quality food and beverages in communities across more than 100 countries." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm) | Not compliant |
| QSR | Restaurant Brands International Inc. | Restaurants; may serve alcohol or pork | No short passage found; [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1618756/000161875626000017/qsr-20251231.htm) | Not compliant |
| SBUX | STARBUCKS CORP | Restaurants; may serve alcohol or pork | "Starbucks is the premier roaster, marketer, and retailer of specialty coffee in the world, operating in 91 markets." [Form 10-K for the year ended 2026-09-27](https://www.sec.gov/Archives/edgar/data/829224/000082922426000162/sbux-20260927.htm) | Not compliant |
| YUM | YUM BRANDS INC | Restaurants; may serve alcohol or pork | "The principal items purchased include chicken, cheese, beef and pork products, paper and packaging materials." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1041061/000104106126000084/yum-20251231.htm) | Not compliant |
| YUMC | Yum China Holdings, Inc. | Restaurants; may serve alcohol or pork | "Our growing restaurant network consists of our flagship KFC and Pizza Hut brands, as well as emerging brands such as Lavazza, Huang Ji Huang, Little Sheep and Taco Bell." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1673358/000119312526082824/yumc-20251231.htm) | Not enough data |

### Retail

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| COST | COSTCO WHOLESALE CORP /NEW | General or food retailer; sells some of alcohol, pork or tobacco | "Foods and Sundries (including sundries, dry grocery, candy, cooler, freezer, liquor, and tobacco) • Non-Foods (including consumer electronics, appliances, small electrics, health and beauty aids, hardware, lawn and garden, sporting goods, tires, toys and seasonal, automotive, stamps, tickets, …" [Form 10-K for the year ended 2026-08-30](https://www.sec.gov/Archives/edgar/data/909832/000090983226000093/cost-20260830.htm) | Not enough data |
| DG | DOLLAR GENERAL CORP | General or food retailer; sells some of alcohol, pork or tobacco | "perishables (such as milk, eggs, bread, refrigerated and frozen food, beer, wine and produce);" [Form 10-K for the year ended 2026-01-30](https://www.sec.gov/Archives/edgar/data/29534/000110465926032325/dg-20260130x10k.htm) | Not enough data |
| DLTR | DOLLAR TREE, INC. | General or food retailer; sells some of alcohol, pork or tobacco | "Consumable merchandise, which includes everyday consumables such as household paper and chemicals, food, candy, health and personal care products, and in most stores, frozen and refrigerated food; • Discretionary merchandise includes the following: ◦ Variety merchandise, which includes toys, …" [Form 10-K for the year ended 2026-01-31](https://www.sec.gov/Archives/edgar/data/935703/000093570326000025/dltr-20260131.htm) | Not enough data |
| KR | KROGER CO | General or food retailer; sells some of alcohol, pork or tobacco | "The Company is a food and drug retailer that operates 2,697 supermarkets, 2,250 pharmacies and 1,731 fuel centers in 35 states and the District of Columbia while also operating online through a digital ecosystem to offer customers an omnichannel shopping experience." [Form 10-K for the year ended 2026-01-31](https://www.sec.gov/Archives/edgar/data/56873/000110465926037723/kr-20260131x10k.htm) | Not compliant |
| TGT | TARGET CORP | General or food retailer; sells some of alcohol, pork or tobacco | No short passage found; [Form 10-K for the year ended 2026-01-31](https://www.sec.gov/Archives/edgar/data/27419/000002741926000016/tgt-20260131.htm) | Not enough data |
| WMT | Walmart Inc. | General or food retailer; sells some of alcohol, pork or tobacco | "Walmart U.S. does business primarily in three strategic merchandise units, listed below: • Grocery consists of a full line of grocery items, including dry grocery, snacks, dairy, meat, produce, deli and bakery, frozen foods, alcoholic and nonalcoholic beverages, as well as consumables such as health and beauty aids, pet supplies, household chemicals, paper goods and baby products;" [Form 10-K for the year ended 2026-01-31](https://www.sec.gov/Archives/edgar/data/104169/000010416926000055/wmt-20260131.htm) | Compliant |

### Soft drinks

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| KDP | Keurig Dr Pepper Inc. | Soft drinks and coffee; the filing names alcohol as an ingredient of some products | "OUR COMPANY Keurig Dr Pepper Inc. is a leading beverage company in North America that manufactures, markets, distributes, and sells hot and cold beverages and single serve brewing systems." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1418135/000141813526000016/kdp-20251231.htm) | Not compliant |
| KO | COCA COLA CO | Soft drinks; also sells some alcoholic drinks | "The Company has also directly entered the alcohol beverage category in numerous markets outside the United States." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/21344/000162828026010047/ko-20251231.htm) | Not compliant |
| PEP | PEPSICO INC | Soft drinks and snacks; licenses its brands for alcoholic drinks | "In 2024, we shifted our alcoholic beverage business away from distribution to a trademark licensing model and flavor sales model and have licensed certain of our brands in certain markets in the United States and internationally." [Form 10-K for the year ended 2025-12-27](https://www.sec.gov/Archives/edgar/data/77476/000007747626000007/pep-20251227.htm) | Not compliant |

### Soft drinks and shops

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| FMX | MEXICAN ECONOMIC DEVELOPMENT INC | Bottles soft drinks and runs convenience stores that sell beer | "Proximity Americas Division Products sales Operates the largest chain of small-format stores in Mexico and Latin America including as some of its principal products as beers, cigarettes, sodas, other beverages and snacks." [Form 20-F for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1061736/000162828026027231/fmx-20251231.htm) | Not compliant |

## Allowed

Until approved they show "not enough data". Approved, the ratios decide.

### Property

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| AMT | AMERICAN TOWER CORP /MA/ | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "Our primary business is the leasing of space on communications sites to wireless service providers, radio and television broadcast companies, wireless data providers, government agencies and municipalities and tenants in a number of other industries." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1053507/000105350726000035/amt-20251231.htm) | Not compliant |
| CCI | CROWN CASTLE INC. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "We believe our towers provide an efficient and cost-effective solution to our wireless tenants' growing infrastructure needs." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1051470/000105147026000016/cci-20251231.htm) | Not compliant |
| DLR | DIGITAL REALTY TRUST, INC. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "is a leading global provider of data center, colocation and interconnection solutions for customers across a variety of industry verticals." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1297996/000110465926015365/dlr-20251231x10k.htm) | Not compliant |
| EQIX | EQUINIX INC | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "We provide each company with access to a choice of business partners and solutions based on their colocation, interconnection and managed IT service needs, and we delivered 99.9999%+ operational uptime across our global data centers during the year ended December 31, 2025." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1101239/000110123926000032/eqix-20251231.htm) | Not compliant |
| ESS | ESSEX PROPERTY TRUST, INC. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "primarily in the ownership, operation, management, acquisition, development and redevelopment of predominantly apartment communities, located along the West Coast of the United States." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/920522/000092052226000003/ess-20251231.htm) | Not compliant |
| EXR | Extra Space Storage Inc. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "OVERVIEW 22 We are a fully integrated, self-administered and self-managed REIT that owns, operates, manages, acquires, develops and redevelops self-storage properties (“stores”) and provides lending to owners of stores located throughout the United States." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1289490/000128949026000011/exr-20251231.htm) | Not compliant |
| IRM | IRON MOUNTAIN INC | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "• Our organic service revenue growth is primarily driven by new and existing digital offerings, traditional records management services and services in our asset lifecycle management ("ALM") business, all of which we expect to grow in the near term and benefit our organic service revenue growth in 2026." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1020569/000102056926000013/irm-20251231.htm) | Not compliant |
| PLD | Prologis, Inc. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "We own, manage and develop high-quality logistics facilities and deliver integrated infrastructure solutions that optimize how our customers operate within our buildings." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1045609/000119312526051453/pld-20251231.htm) | Not compliant |
| PSA | Public Storage | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "Overview Our self-storage operations generate most of our net income, and our earnings growth is impacted by the levels of organic growth within our Same Store Facilities (as defined below) as well as within our Acquired Facilities and Newly Developed and Expanded Facilities (both as defined below)." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1393311/000162828026007696/psa-20251231.htm) | Not compliant |
| SBAC | SBA COMMUNICATIONS CORP | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "The site leasing revenues generated by our international operations were approximately 25.0% of our total revenues during the year ended December 31, 2025, and we anticipate that our revenues from our international operations will continue to grow in the future." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1034054/000103405426000002/sbac-20251231x10k.htm) | Not compliant |
| SPG | SIMON PROPERTY GROUP INC. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "We own, develop and manage premier shopping, dining, entertainment and mixed-use destinations, which consist primarily of malls, Premium Outlets ® , and The Mills ® ." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/1063761/000110465926019419/spg-20251231x10k.htm) | Not compliant |
| VMRK | VIVMARK RESIDENTIAL | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "The Company, a member of the S&P 500, owns and manages rental properties in dynamic metro areas across the U.S." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/906107/000119312526051433/eqr-20251231.htm) | Not enough data |
| VTR | Ventas, Inc. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "We hold a portfolio that includes senior housing communities, outpatient medical buildings, research centers, hospitals and healthcare facilities located in North America and the United Kingdom." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/740260/000074026026000006/vtr-20251231.htm) | Not compliant |
| WELL | WELLTOWER INC. | Owns and rents out property: towers, data centres, warehouses, homes, shops or medical buildings | "Although we have no direct healthcare operations, we invest in seniors housing and healthcare real estate, and our results of operations may be affected by the amount of negative publicity to which the healthcare industry has been subject as a result of our relationships with our operators, managers and tenants." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/766704/000076670426000010/well-20251231.htm) | Not enough data |

## Weapons note only

Not an exclusion. The result carries `weapons_review`, as your ruling of 2026-12-17 says.

### Weapons

| Ticker | Company | What it does | From the filing | Result |
|---|---|---|---|---|
| CW | CURTISS WRIGHT CORP | Most of its sales are parts and electronics for defense | "Curtiss-Wright maintains a strong presence across the naval, aerospace, and ground defense markets, which collectively represent approximately 58% of our annual net sales." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/26324/000162828026007587/cw-20251231.htm) | Not compliant |
| GD | GENERAL DYNAMICS CORP | Makes submarines, tanks and munitions, and business jets | "General Dynamics is a global aerospace and defense company that specializes in high-end design, engineering and manufacturing to deliver state-of-the-art solutions to our customers." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/40533/000004053326000006/gd-20251231.htm) | Not compliant |
| GE | GENERAL ELECTRIC CO | Makes jet engines, including engines for combat aircraft | "Defense & Propulsion Technologies (DPT) is a leading provider of defense engines and critical aircraft systems, and it consists of our Defense & Systems and Propulsion & Additive Technologies businesses." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/40545/000004054526000008/ge-20251231.htm) | Not compliant |
| HWM | Howmet Aerospace Inc. | Makes parts for jet engines and aircraft, including military ones | "Howmet’s products are used in a variety of military applications, including military aircraft." [Form 10-K for the year ended 2025-12-31](https://www.sec.gov/Archives/edgar/data/4281/000000428126000012/hwm-20251231.htm) | Not compliant |
| SPCX | SPACE EXPLORATION TECHNOLOGIES CORP | Launches rockets and runs satellites, including for national security customers | "“Starshield” refers to a secure satellite network designed specifically for government customers and national security applications." [prospectus filed 2026-06-12](https://www.sec.gov/Archives/edgar/data/1181412/000162828026042639/spaceexplorationtechnologi.htm) | Not compliant |
| WWD | Woodward, Inc. | Makes control systems for aircraft, including military aircraft and missiles | "Our aerospace systems and components optimize the performance of fixed wing and rotorcraft platforms in commercial, business and military aircraft, missiles, weapons, and other equipment." [Form 10-K for the year ended 2026-09-30](https://www.sec.gov/Archives/edgar/data/108312/000119312526468267/wwd-20260930.htm) | Compliant |
