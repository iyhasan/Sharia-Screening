# Rulings: recognised positions for every screening decision

As of 2026-12-18. Tracker: Feature "Fiqh sources for every screening decision"
(`6b2546f57854e197ae6e8833`). The owner directed on 2026-12-18 that every rule be
grounded in Islamic jurisprudence and that the tool support multiple rulings
users can choose between. This file lists, for each decision the screen makes,
the positions held by standard-setters, index providers, national boards and
scholars, each with its source. **It decides nothing.** The owner and users
choose; `docs/OWNER-DECISIONS.md` records what the owner has chosen so far.

## How to read this file

- Every position names its source key (see the register below) and the
  clause, section or page.
- **Status of each source:**
  - **P**: primary text read in full or in the relevant part.
  - **PM**: primary text read in a mirror or archive copy (Wayback, a
    third-party upload, or an annotated copy), not on the issuer's own site.
  - **S**: **secondary, unverified**. The position is reported by someone else;
    the original was not read. Do not build a default on an S source alone.
- Quotes are exact and short. Arabic, Malay and Indonesian texts are summarised
  in our own words, never put in quotation marks as if they were the source.
- Each decision point ends with a table of **variant ids** (`point.variant`)
  for the selectable-rulings engine, what the variant does, its sources, and
  whether the owner's current default uses it.
- "Owner default" means the behaviour coded after the owner's rulings of
  2026-12-17. Where an owner ruling matches no source exactly, the table says so.

## Source register

| Key | Source | Date | Where | Status |
|---|---|---|---|---|
| AAOIFI-21 | AAOIFI Shari'ah Standard No. 21, *Financial Paper (Shares and Bonds)*, English edition; book pages 557–581 of the collected standards | adopted 15–20 May 2004 (Shari'ah Board meeting 12, Madinah) | https://aaoifi.com/wp-content/uploads/2020/08/SS-21-Financial-Paper-Shares-and-Bonds.pdf | P (English; the Arabic original was not read) |
| AAOIFI-59 | AAOIFI Shari'ah Standard No. 59, *Sale of Debt*, section 8 | issued 29 Dec 2018 | State Bank of Pakistan annotated copy: https://pkic.com/wp-content/uploads/2025/07/SS-59-Sale-of-Debt.pdf | PM |
| IIFA-9 | IIFA Resolution 9 (9/2), *Insurance and Reinsurance* | 2nd session, Jeddah, 22–28 Dec 1985 | https://iifa-aifi.org/en/32229.html | P (official English) |
| IIFA-60 | IIFA Resolution 60 (11/6), *Bonds* | 6th session, Jeddah, 14–20 Mar 1990 | https://iifa-aifi.org/en/32428.html | P (official English) |
| IIFA-63 | International Islamic Fiqh Academy (OIC), Resolution 63 (1/7), *Financial Markets* | 7th session, Jeddah, 9–14 May 1992 | https://iifa-aifi.org/en/32438.html | P (official English) |
| IIFA-77 | IIFA Resolution 77 (8/8), *Shareholding in Joint-Stock Companies Dealing with Riba* | 8th session, Brunei, 21–27 Jun 1993 | https://iifa-aifi.org/en/32481.html | P |
| IIFA-87 | IIFA Resolution 87 (4/9), *Investment in Shares and Investment Units* | 9th session, Abu Dhabi, 1–6 Apr 1995 | https://iifa-aifi.org/en/32514.html | P |
| IIFA-130 | IIFA Resolution 130 (4/14), *Modern Companies: Holding and Other Companies* | 14th session, Doha, Jan 2003 | https://iifa-aifi.org/en/32864.html | P |
| IIFA-149 | IIFA Resolution 149 (7/16), *Medical Insurance* | 16th session, Dubai, 9–14 Apr 2005 | https://iifa-aifi.org/en/32909.html | P (official English) |
| IIFA-188 | IIFA Resolution 188 (3/20), *Pursuit of Research on Islamic Sukuk*, section Fifth (trading of securities) | 20th session, Oran, 13–18 Sep 2012 | https://iifa-aifi.org/en/33034.html | P (web text, some sentences garbled) |
| IIFA-226 | IIFA Resolution 226 (10/23), *Majority and Subordination in Financial Transactions* | 23rd session, Madinah, 28 Oct – 1 Nov 2018 | https://iifa-aifi.org/en/33122.html | P (web text, some sentences garbled) |
| MWL-14 | Islamic Fiqh Council of the Muslim World League, 14th session, Resolution 4 | Makkah, Jan 1995 | reproduced at https://erej.org/الأسهم-المختلطة/ and Islamweb fatwa 66665 | S |
| LAJNAH | *Fatawa al-Lajnah al-Da'imah*, first collection (ed. al-Duwaysh): fatwa 6823 (vol. 14 pp. 310–311), fatwa 8996 (vol. 13 p. 508) | — | https://shamela.ws/book/8381/10533, https://shamela.ws/book/8381/9996 | PM |
| IBNBAZ | *Majmu' Fatawa wa Maqalat Ibn Baz* 19/143 and 19/327 | 19/327 answered 5/10/1419 AH | https://binbaz.org.sa/fatwas/18074, https://binbaz.org.sa/fatwas/18813 | P |
| IBN-UTH | Ibn Uthaymeen, *Liqa' al-Bab al-Maftuh* tape 2 (transcription); *Majmu' Fatawa* 18 Q.119 as quoted by IslamQA 45929 | — | https://al-fatawa.com/fatwa/36236 | S |
| USMANI | Muhammad Taqi Usmani, *An Introduction to Islamic Finance*, chapter "Islamic Investment Funds" (equity fund; conditions for investment in shares), book pp. 142–146 of the scanned edition; publisher of the scan not confirmed | foreword dated Karachi, 29 Jun 1998 | https://archive.org/download/EnglishislamicBooks_MAE/219IntroductionToIslamicFinance.pdf | PM |
| ISLAMQA | IslamQA (Shaykh M. S. al-Munajjid), fatwas 349427 (8 Jan 2022), 112445 (28 May 2013), 383342 (22 Sep 2022), 286248 (24 Mar 2018, quoting Permanent Committee fatwa 15/246), 221522 (12 Apr 2016) | — | https://islamqa.info/ar/answers/349427 etc. | P (as that site's position) |
| MUFTIONLINE | Mufti Zakaria Makada, approved by Mufti Ebrahim Salejee, question 104207 | no date shown | https://islamqa.org/hanafi/muftionline/104207/is-rental-income-from-certain-tenants-halal-or-haram/ | P (as that site's position) |
| ASKIMAM | Darul Iftaa Blackburn, approved by Mufti Ebrahim Desai, question 102592 | no date shown | https://islamqa.org/hanafi/askimam/102592/what-are-the-constituents-of-an-impermissible-tenant/ | P (as that site's position) |
| ISLAMWEB | Islamweb fatwa centre, fatwa 66665 | 4 Sep 2005 | islamweb.net | P (as that site's position) |
| DARIFTA | Dar al-Ifta al-Misriyya, fatwa 5111 (bank interest, 25 Aug 2020) and fatwa 4059 (disposing of haram money, 24 Jul 2017) | — | https://www.dar-alifta.org/ar/fatwa/details/15661/, https://www.dar-alifta.org/ar/fatwa/details/13909 | P |
| SPSH | S&P Shariah Indices Methodology | Nov 2026 | spglobal.com (403 to automated clients); Wayback copy http://web.archive.org/web/20261204034409/https://www.spglobal.com/spdji/en/documents/methodologies/methodology-sp-shariah-indices.pdf | PM |
| DJIM | Dow Jones Islamic Market Indices Methodology, Appendix A | Sep 2026 | https://www.spglobal.com/spdji/en/documents/methodologies/methodology-dj-islamic-market-indices.pdf (Wayback copy of 2026-10-16) | PM |
| SPFAQ | S&P Shariah Indices Methodology FAQ. **Outdated** (c. 2012; contradicts the current methodology); used for definitions only | c. 2012 | https://www.spglobal.com/spdji/en/documents/additional-material/faq-shariah-indices-methodology.pdf | PM |
| MSCI | MSCI Islamic Index Series Methodology (Islamic Series and Islamic M-Series) | Jul 2025; Oct 2024 version for history | https://www.msci.com/documents/10199/11c651fc-44a0-2740-be99-2163f074fcce | P |
| FTSE-YAS | FTSE Yasaar Global Equity Shariah Index Series Ground Rules v4.6, and the Yasaar Shariah board's opinion for the series | Feb 2026; opinion Feb 2024 | https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-yasaar-global-equity-shariah-index-series-ground-rules.pdf; .../documents/other/ftse-global-equity-shariah-index-series-fatwa.pdf | P |
| FTSE-IR | FTSE IdealRatings Islamic Index Series Ground Rules v1.7, and Screening Guide v1.4 | Jul 2026; Mar 2026 | https://www.lseg.com/content/dam/ftse-russell/en_us/documents/ground-rules/ftse-idealratings-islamic-index-series-ground-rules.pdf | P |
| FR-IR | FR IdealRatings Islamic Indices Methodology v1.1 (former Refinitiv family; states an AAOIFI basis) | Mar 2024 | https://www.lseg.com/content/dam/ftse-russell/en_us/documents/methodology/idealratings-islamic-indices-methodology.pdf | P |
| SC-MY | Securities Commission Malaysia, Shariah Advisory Council: current screening methodology page; FAQ on the 2013 revision; SAC 281st meeting (11 Jul 2024); SAC 288th/296th meetings (24 Feb and 13 Nov 2025) | 2013–2025 | https://www.sc.com.my/development/icm/shariah-compliant-securities/shariah-compliant-securities-screening-methodology | P |
| RAJHI | Al Rajhi Bank Shari'ah Board controls for trading in securities, as published by Al Rajhi Capital (no resolution number or date on the page) | live Dec 2026 | https://alrajhi-capital.sa/shariah-group/about-us-guidelines | P |
| RAJHI-2024 | Argaam report of Al Rajhi Capital's list citing board resolution 485 | 6 May 2024 | https://argaam.com/ar/article/articledetail/id/1751741 | S |
| ALBILAD | Bank Albilad Shari'ah Board, *al-Dawabit al-Mustakhlasa min Qararat al-Hay'a al-Shar'iyya*, Dar al-Maiman, 1st ed. 1434 AH, rules 503–538 (pp. 146–162) | 2013 | https://saaid.org/book/19/12822.pdf | P (pp. 154 and 161 checked on the page image) |
| ALBILAD-2019 | Argaam report of Albilad's Q1-2019 list | 3 Jul 2019 | https://argaam.com/ar/article/articledetail/id/1298979 | S |
| OSAIMI | Dr. Muhammad bin Saud al-Usaimi (Almaqased Center), *al-Manhajiyya al-Maliyya al-Shar'iyya* (2 pp.), and the 2020 list with purification per share | c. 2012; list Jul 2021 | https://static.mubasher.info/File.Story_File/المنهجية%20المالية%20الشرعية.pdf; https://argaamplus.s3.amazonaws.com/961f4bd9-3eae-4505-852f-50e007306613.pdf | PM |
| OJK | Indonesia, POJK No. 8 of 2025 on the Sharia Securities List (OJK's English translation; Indonesian prevails). Revokes POJK 35/2017 | 25 Apr 2025 | https://www.ojk.go.id/en/regulasi/Documents/Pages/POJK-8-2025/ | P |
| DSN-40 | DSN-MUI Fatwa 40/DSN-MUI/X/2003, capital market | 2003 | https://tafsirq.com/index.php/id/fatwa/dsn-mui/pasar-modal-dan-pedoman-umum-penerapan-prinsip-syariah-di-bidang-pasar-modal | PM |
| KMI | Pakistan Stock Exchange KMI indices (Meezan Bank Shariah adviser): notice PSX/N-244 (26 Feb 2026); All Shares Islamic Index brochure (c. 2015) §1.1.1; PSX Islamic Capital Market page and FAQ | 2015–2026 | https://dps.psx.com.pk/download/attachment/271129-1.pdf; https://www.psx.com.pk/psx/resources-and-tools/islamic-capital-market | P |
| UAE-HSA | UAE Higher Shari'ah Authority Resolution 18/3/2018: AAOIFI standards binding on UAE Islamic financial institutions from 1 Sep 2018 | 4 Jul 2018 | https://www.centralbank.ae/media/rg0l3wlg/the-higher-shari-ah-authority-resolution-no-18-3-2018.pdf | P |
| MAJALLA | *Majallat al-Ahkam al-'Adliyya*, arts. 4–10, 72–73 | 1869–76 | OpenITI text | PM |
| SUYUTI | al-Suyuti, *al-Ashbah wa al-Naza'ir*, vol. 1 | d. 911 AH | OpenITI text (Shamela 0021719) | PM |

Not read, so nothing below rests on them: the Arabic original of AAOIFI-21;
AAOIFI SS 12 (Sharikah) except through SS 21's cross-references; Al Rajhi
resolution 485 itself (and the "No. 48, 23/8/1422 AH" resolution SS 21 cites);
SC Malaysia's list PDF and its disposal notes; Alinma; the European Council
for Fatwa and Research (no resolution found); STOXX, Nasdaq and HSBC Islamic
indices; the primary texts of al-Qaradawi and Bin Bayyah.

---

## 1. May one invest in mixed companies at all?

A mixed company has a permissible core business but borrows or deposits at
interest, or earns some prohibited income.

### Positions

**Permit, under conditions.**
- **AAOIFI-21 3/4 (p. 563).** The rule starts from prohibition: "The
  fundamental rule is that of prohibition". Mixed companies are then exempted
  when 3/4/1–3/4/4 hold: no prohibited objective in the memorandum, interest
  debt and interest deposits each within 30% of market capitalisation, and
  prohibited income within 5%. Both 3/4/2 and 3/4/3 add that borrowing or
  depositing at interest remains prohibited whatever the amount. 3/4/8: the
  conditions must hold throughout the holding, or the investment must be given
  up.
  - Basis (Appendix B, pp. 573–574): removal of hardship, general need,
    widespread practice, and the principles of surplus, shortage and
    predominance. It also cites the permissibility of dealing with someone most
    of whose wealth is lawful, and separation of bargains (*tafriq al-safqa*)
    "according to some Jurists". It says most fatwa bodies and Islamic banks'
    boards hold this view, naming the Al Rajhi board's resolution 48 of
    23/8/1422 AH. Classical sources it footnotes: al-Qarafi *al-Furuq* 4:104,
    *al-Muwafaqat* 1:37, Ibn al-Arabi *Ahkam al-Qur'an* 4:1804, Ibn 'Abd
    al-Salam *Qawa'id al-Ahkam* 1:18, 41–45; Ibn Nujaym *al-Ashbah* pp. 112–114;
    Ibn Taymiyya *Majmu' al-Fatawa* 29:48.
- **USMANI (pp. 142–145).** Permits shares of a company whose main business
  is lawful, even if it borrows or deposits at interest. His argument: company
  decisions are taken by the majority, so a dissenting shareholder has not
  consented to them. Conditions: the main business is lawful; the shareholder
  voices disapproval of interest dealings, preferably at the annual general
  meeting; the interest share of the dividend goes to charity; and the company
  holds some illiquid assets (see §6). He reports that a strict view forbids
  such shares and that "a large number of the present day scholars" do not hold
  it.
- **RAJHI (P).** Three classes: permissible, prohibited, mixed. Mixed shares
  are allowed under the board's ratio controls, and only to the extent of
  need: if compliant companies meet the need, use them. (The page applies the
  need limit to "type two", which is its prohibited class; read here as a
  slip for type three, the mixed class.) The board calls its
  ratios *ijtihad* open to revision.
- **ALBILAD rule 505 (p. 154, P).** Permits shares of companies whose original
  activity is lawful despite some prohibited dealings, within four limits (see
  §3–§5). The shareholder must object to the prohibited dealings and push the
  company to correct them where possible.
- **Index providers and regulators** (SPSH, DJIM, MSCI, FTSE-YAS, FTSE-IR,
  FR-IR, SC-MY, OJK, KMI) all screen mixed companies by ratios rather than
  excluding them. **UAE-HSA** makes AAOIFI standards, so SS 21, binding on UAE
  Islamic institutions.
- **Reported permitters (S):** Shaykh Abdullah al-Mani' (general need,
  purification required), Dr. Ali al-Qaradaghi, Wahbah al-Zuhayli, Jordan
  Islamic Bank's board, the al-Baraka symposium, Kuwait Finance House fatwa 692
  (only to reform the company); al-Qaradawi is said to permit in *Fatawa
  Mu'asira* vol. 3, and Bin Bayyah is listed among permitters. Sources:
  islamonline.net/23494, erej.org, Islamweb 66665. Unverified.

**Forbid.**
- **IIFA-63, First, clause 1.3 (P).** The primary judgment on joint-stock
  companies that "may sometimes engage in prohibited transactions" such as
  riba is prohibition, even when their main activities are lawful. The Academy
  twice referred the question of a need-based exception for further study
  (IIFA-77, IIFA-87) and never adopted one. IIFA-130 forbids shares where the
  main business is forbidden and sets no tolerance.
- **MWL-14, Resolution 4 (S).** No Muslim may buy shares of companies or banks
  that deal partly in riba if he knows it; one who learns after buying must
  exit. The resolution's text is consistent across reproductions but was not
  read on the League's site.
- **LAJNAH fatwas 6823 and 8996 (PM).** Investing in companies that deal in
  riba or anything prohibited is forbidden; when in doubt, abstain. One who
  holds such shares sells, keeps his capital and gives the rest to charity.
- **IBNBAZ 19/327 (P).** Not permitted to invest in riba banks or in companies
  that deal with them; he cites Qur'an 5:2 and the hadith cursing all parties
  to riba (Muslim 1598).
- **IBN-UTH (S).** Bank shares forbidden outright; other companies forbidden if
  they deposit or borrow at interest. For someone already holding them: give
  away the riba proportion, or half the profit as a precaution if it is
  unknown. No primary support was found for the claim that he permitted buying
  mixed shares with purification.
- **ISLAMQA 349427 (P).** Mixed shares are forbidden however small the riba;
  the 30%/5% thresholds are called a weaker view, and purification does not
  remove the sin. ISLAMWEB 66665 takes the same view.
- **OSAIMI (PM).** His "pure" list admits no riba financing and no riba
  investment at all: a zero-tolerance screen. His later lists also report a
  "mixed" class, which, per his methodology, is not endorsed.

**A distinct premise.** DARIFTA fatwa 5111 holds dealing with banks and taking
their interest permissible. It does not rule on mixed shares, but on its
premise interest deposits would not taint a company. Recorded for
completeness; no variant is proposed from it.

### The underlying fiqh

- **For permission:** removal of hardship (Qur'an 2:185); general need and
  widespread affliction; *the little is overlooked*; the majority takes the
  ruling of the whole (*al-'ibra bi al-ghalib*); the subsidiary follows the
  principal (*al-tabi' tabi'*); the hadith *a third, and a third is much*
  (Bukhari 2742, Muslim 1628) used by analogy to treat less than a third as
  little. Summary of the arguments: al-'Usaymi, *al-Ashum al-Mukhtalita*, via
  https://saaid.org/fatwa/sahm/102.htm (S). No classical text was found applying
  the one-third rule to mixed holdings: it is a modern analogy from bequests.
- **Against:** Qur'an 2:278–279, 3:130, 5:2; Muslim 1598; the board acts as the
  shareholders' agent, so they are parties to its riba (MWL-14 reasoning, S);
  *what intoxicates in large amounts is forbidden in small amounts* applied to
  riba; and the rebuttal that the one-third hadith concerns bequests, not riba.

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `mixed_companies.permit_with_screens` | Mixed companies pass if they meet the ratio screens; purification applies | AAOIFI-21 3/4; USMANI; RAJHI; ALBILAD 505; all index providers and regulators | **Yes** |
| `mixed_companies.forbid_any_riba` | Any interest-bearing debt, interest-bearing deposit or interest/prohibited income above zero fails the stock (only "pure" companies pass) | IIFA-63 1.3; LAJNAH 6823, 8996; IBNBAZ 19/327; MWL-14 (S); IBN-UTH (S); ISLAMQA; OSAIMI | No |

Usmani's AGM objection and Al Rajhi's need limit are
duties of the investor, not tests on the company; they belong in the report
text, not in the verdict.

---

## 2. Prohibited business activities

### How each source applies its list

- **AAOIFI-21** has no list. 2/1 forbids companies whose objectives are
  prohibited, naming "manufacturing of liquor, trading in swine or transactions
  in Riba". 3/4/1 adds that the memorandum must not state an objective of
  dealing in interest or prohibited goods "like pork". Anything else prohibited
  is caught only through the 5% income limit (3/4/4). Note: the English 2/1
  continues "If the objectives of the corporation are impermissible, the
  formation of the corporation is permissible too", which contradicts its own
  first sentence and Appendix B. It looks like a translation slip; the Arabic
  was not read.
- **SPSH, DJIM, KMI, RAJHI, OSAIMI, OJK** exclude the business itself; the 5%
  non-permissible income test then applies to everyone else.
- **FTSE-YAS, FTSE-IR, FR-IR, SC-MY** exclude a company whose revenue from
  the listed activities (with interest, in SC-MY, FTSE-YAS and FR-IR) goes over
  5% (SC-MY: reaches 5%): a tolerance, not a core-business test.
- **MSCI §2.1** does both: it excludes companies "directly active in, or derive
  more than 5% of their revenue" from the listed activities.
- **SC-MY** adds a qualitative test: the public perception or image of the
  activity from the standpoint of Islamic teaching.

### Activity by source

Y = excluded as a business; 5% = counted in a 5% revenue tolerance; Y or 5% = either
(MSCI); — = not named.

| Activity | AAOIFI-21 | SPSH | DJIM | MSCI | FTSE-YAS | FTSE-IR | FR-IR | SC-MY | RAJHI | OJK | KMI | Owner default |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Alcohol | Y (2/1) | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | Y | Y | Y | Y |
| Pork | Y (2/1, 3/4/1) | Y | Y (incl. venues selling pork) | Y or 5% | 5% | 5% | 5% | 5% | Y | Y | Y | Y |
| Non-halal meat or food | — | — | — | — | 5% | 5% (non-Islamic slaughter) | — | 5% (incl. food without halal certification) | — | Y | Y | — |
| Gambling | — | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | Y | Y | Y | Y |
| Conventional banking and lending | Y (riba, 2/1) | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | Y | Y | Y | Y |
| Conventional insurance | — | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | — | Y | Y | Y |
| Other conventional finance (asset management, brokerage, exchanges) | — | Y | Y | Y or 5% | 5% | 5% | 5% | 5% (share trading, stockbroking) | Y (bond funds, debt trading) | — | Y | mixed (revenue check) |
| Credit cards, card networks | — | variant only¹ | — | Y or 5% ("credit cards") | — | 5% ("credit cards") | — | — | — | — | — | Y (V, MA, AXP by name) |
| Tobacco | — | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | Y | 5%² | Y ("ethical grounds") | Y |
| Recreational cannabis | — | Y | Y | Y or 5% | 5% | 5% | — | — | — | — | — | — |
| Adult entertainment | — | Y | Y | Y or 5% | 5% | 5% | 5% | 5% | Y (immoral media) | Y | Y | Y |
| Music | — | Y | Y | Y or 5% (incl. instruments) | 5% | 5% | 5% | 5%³ | — | — | Y³ | mixed |
| Cinema, TV broadcasting | — | Y⁴ | Y | Y or 5% | 5% (cinema) | 5% | 5% | 5% (cinemas) | — | — | Y³ | mixed |
| Hotels | — | — | via pork only | Y or 5% (not in predominantly Muslim countries) | 5% | — | 5% | removed 2016⁵ | — | — | — | mixed |
| Weapons, defense | — | —⁶ | non-defense weapons only | Y or 5% | 5% | 5% | 5% | — | — | — | arms for impermissible use; explosives | listed companies only⁷ |
| Advertising | — | Y (of prohibited goods, or contrary to Islam) | — | — | — | 5% (advertising services generally) | — | — | — | — | — | — |
| Deferred trading of gold and silver | — | Y | — | — | — | 5% (hedging) | — | — | — | — | — | — |

1. Only the "S&P 500 Shariah Industry Exclusions" variant (SPSH p. 9) removes
   GICS 40201060 Transaction & Payment Processing Services; the base S&P
   Shariah screen does not.
2. OJK counts cigarettes as non-halal income under its 5% income test; it does
   not exclude the business.
3. As "Shariah non-compliant entertainment" (SC-MY) or "non-compliant
   entertainment" (KMI, citing Pakistan's Shariah Governance Regulations 2023).
4. SPSH excepts news, sports, children's and educational channels.
5. SC-MY FAQ: hotel and resort operations were removed from the old 20% list
   by the SAC's 184th meeting (28 Apr 2016).
6. SPSH's base list omits defense. Its "Industry Exclusions" variant removes
   Aerospace & Defense. The outdated SPFAQ called weapons permissible.
7. Owner ruling 2026-12-17: weapons are not prohibited in themselves; only
   companies the caller's own cited reviews exclude (docs/COMPANY-REVIEWS.md) are
   excluded, others carry `weapons_review`. The package ships no list since 0.5.0. No fiqh source or methodology read
   uses this criterion; its sources are UN and human-rights reports.

### Insurers, middlemen, landlords and shops

These are rulings on a person's own work or property. Applying them to a company's shares is this
project's reading.

- **Conventional insurance** is prohibited (IIFA-9), and so is medical insurance through a
  commercial insurer (IIFA-149). That covers health insurers.
- **Insurance brokers:** not allowed. One may not profit from arranging a prohibited contract
  (ISLAMQA 286248).
- **Landlords:** rent is unlawful when the unlawful use is the purpose of the lease, and lawful when
  the tenant sins on the side or without the landlord's knowledge (ISLAMQA 221522). ASKIMAM allows
  a bottle store or a bank as tenant on Abu Hanifa's view, but not a casino. MUFTIONLINE says to
  avoid both a casino and an interest lender. All three are against letting to a casino.
- **Shops selling some alcohol:** MUFTIONLINE allows letting to a supermarket because most of what
  it sells is lawful, and gives no percentage. For shares, AAOIFI-21 3/4/4 sets the limit at 5% of
  income.
- **What the package does:** it excludes insurers and insurance brokers. An SEC code that mixes
  lawful and unlawful business, such as health plans (6324), hotels or property, is unknown until a figure or a company review settles it, which is
  the safer side.

### Islamic banks and insurers

- **Exempt from the screens if certified:** MSCI (Appendix 3: separate entity
  for Sharia-compliant dealings only, binding Sharia board, documented in
  formation papers and audited accounts); FTSE-IR; SPSH (Shariah board over all
  activities, all products and investments Islamic, and a pass on the ratio
  screens); DJIM (incorporated Islamic banks and takaful; converting banks under
  four conditions).
- **Not exempt, but not caught:** SC-MY and KMI exclude only *conventional*
  finance and leave Islamic financing out of the ratios. FTSE-YAS excludes
  "non-Islamic" banking, finance and insurance but says nothing about Islamic
  financing in its ratios.
- **Left off the list:** OSAIMI omits Islamic banks and compliant insurers
  because their own boards handle purification.
- **AAOIFI-59 8/1** names "shares of joint-stock companies, including Islamic
  banks" as tradable despite their debts.
- **Owner default:** an Islamic name alone does not exempt (owner ruling
  2026-12-23: exempt only from a cited, certified list, not built yet).

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `sector_list.owner` | The owner's table and keywords (`industry_classification.json`) | Owner rulings 2026-12-17 | **Yes** |
| `sector_list.aaoifi_named` | Excludes only what SS 21 names (liquor, swine, riba-based business); the rest is left to the 5% income test | AAOIFI-21 2/1, 3/4/1 | No |
| `sector_list.sp_shariah` / `.djim` / `.msci` / `.ftse_yasaar` / `.ftse_idealratings` / `.fr_idealratings` / `.sc_malaysia` / `.ojk` / `.kmi` / `.al_rajhi` | That source's list, as in the table above | as named | No |
| `sector_tolerance.core_business` | A listed activity excludes when it is the company's business | AAOIFI-21 2/1, 3/4/1; SPSH; DJIM; MSCI §2.1; KMI; RAJHI; OJK | **Yes** |
| `sector_tolerance.revenue_5pct` | A listed activity excludes only when its revenue passes the 5% limit | FTSE-YAS §4.3.1; FTSE-IR §4.3.1; FR-IR §5.1.1; SC-MY (MSCI §2.1 applies both tests) | No |
| `defense.excluded` | Defense and weapons makers are excluded (or counted in the 5% tolerance) | MSCI; FTSE-YAS; FTSE-IR; FR-IR | No |
| `defense.non_defense_weapons_only` | Only weapons for other than defense (or impermissible use) are excluded | DJIM; KMI | No |
| `defense.not_excluded` | Defense screens on ratios like any company | SPSH (base); SC-MY; AAOIFI-21 (not named) | No |
| `defense.listed_companies_only` | Only companies on the owner's cited list are excluded; others flagged `weapons_review` | Owner ruling 2026-12-17 (no fiqh source) | **Yes** |
| `card_networks.excluded` | Card networks and payment processors are excluded, by the caller's company reviews since 0.5.0 (the package ships no company list) | Owner ruling; SPSH Industry Exclusions variant; MSCI and FTSE-IR list "credit cards" | **Yes** |
| `card_networks.screen_by_ratios` | Screened like any company | SPSH base; DJIM; FTSE-YAS | No |
| `islamic_fi.exempt_if_certified` | A certified Islamic bank or takaful insurer skips the business and ratio screens | MSCI App. 3; FTSE-IR; SPSH; DJIM | Ruled 2026-12-23, not coded |
| `islamic_fi.no_exemption` | Islamic institutions are screened like anyone else | None; what the code does | Until the certified list exists |

---

## 3. Interest-bearing debt

### Positions

| Source | Limit | At the limit | Denominator | What counts |
|---|---|---|---|---|
| AAOIFI-21 3/4/2 | 30% | passes ("does not exceed") | market capitalisation (the date or averaging is not stated) | "loan on interest – whether long-term or short-term" |
| SPSH p. 7 | 30% (33% until 18 Sep 2026) | fails ("<") | 36-month average market value of equity | debt; per the outdated SPFAQ, interest-bearing borrowings incl. overdrafts, not Islamic debt |
| DJIM App. A | 30% (33% until 18 Sep 2026) | fails ("must be less than") | trailing 24-month average market cap | interest-bearing debt |
| MSCI §2.2 (Islamic Series) | 33.33%; new entrants 30%; a member between 33.33% and 35% is kept while its average ratio stays within 33.33%, and fails after three consecutive reviews above 33.33% | passes (members kept while ratios "do not exceed" the threshold) | total assets | total debt; Sharia-compliant debt left out only for GCC, Bangladesh, Egypt, Indonesia, Malaysia, Pakistan, Turkey |
| MSCI (M-Series) | 33.33%; entry 30% | passes | 36-month average market cap | as above |
| FTSE-YAS §4.3.2 | 33.333%; status changes only after two quarters outside 31.667–35% | fails ("less than") | total assets | debt |
| FTSE-IR §4.4 | 33% | passes (fails if it "exceeds 33%") | 24-month average daily market cap, or total assets if larger | conventional debt |
| FR-IR §5.1 | 30% | passes ("should not exceed") | 12-month average market cap | interest-bearing debt |
| SC-MY | 33% | fails ("less than") | total assets | interest-bearing debt only; Islamic financing and sukuk excluded |
| KMI (PSX/N-244) | 33% from the Nov 2026 recomposition (37% before) | fails ("less than") | total assets | bonds, TFCs, commercial paper, conventional bank loans, finance leases, hire purchase, issued preference shares (brochure §1.1.1) |
| OJK Art. 2 | 45%, to fall to 33% within ten years (Arts. 2(2), 35) | passes ("does not exceed") | total assets | interest-based debt |
| RAJHI (current page) | 33% | passes (not exceed; our translation) | enterprise value, unless it is lower than total assets; EV is not defined | riba borrowing, long or short term |
| RAJHI-2024 (S) | 30% | passes | market value, averaged per quarter, unless lower than book value | riba borrowing |
| ALBILAD rule 505 | 30%; and interest cost or other prohibited expense within 5% of total expenses | passes (not more than; our translation) | total assets (p. 155: classification uses assets, not market value) | prohibited financing; p. 156: bank facilities, bonds and bank commissions in the accounts are presumed prohibited unless shown otherwise |
| ALBILAD-2019 (S) | 33% | passes | total assets | prohibited loans |
| OSAIMI; IIFA-63; LAJNAH; IBNBAZ; ISLAMQA | zero | — | — | any riba borrowing |

Notes:
- **Why 30% or a third.** AAOIFI-21's basis appendix does not explain the
  figure. Secondary literature traces both to the hadith *a third, and a third
  is much* by analogy (see §1; S).
- **The owner's "book method".** The engine labels its total-assets method
  `aaoifi_book_method`, but AAOIFI-21 states debt and deposits against market
  capitalisation only. The only source read that sets **30% of total assets**
  is ALBILAD rule 505. Every other total-assets source uses 33% (or 45% in OJK).
- **Market-cap date.** No source read takes market cap at today's price.
  AAOIFI-21 3/4/5 says percentages come from "the last budget or verified
  financial position". The index providers average 12, 24 or 36 months of
  market cap; RAJHI-2024 (S) averages each quarter. How each averages:
  MSCI §2.2 (M-Series) takes month-end market caps of the 36 months before the
  rebalancing, or fewer months when less data exists; FTSE-IR §4.4 takes the "average
  daily market capitalisation for the prior 24 months"; FR-IR §5.1 says "preceding
  12-month average" without daily or month-end. SPSH and DJIM were not re-read (their PDFs
  answer 403 to automated clients), so their frequency is not recorded.
- **What counts as debt**: no source
  names convertible notes or credit lines. KMI counts finance leases, hire
  purchase and issued preference shares. ALBILAD presumes bank facilities
  prohibited unless shown otherwise.
- **Finance leases** are where the sources differ: KMI counts them, and the
  others name loans or "debt" without naming leases. Hence `debt_scope` below.
  Convertible notes and credit lines are loans, so every variant counts them;
  no methodology distinguishes a zero-coupon convertible. IIFA-60 clause 2 forbids
  zero-coupon bonds as loans sold below nominal value, the discount being the riba; it
  does not mention convertibles. Owner ruling 2026-12-23: a 0% note shown to be issued
  at full value is not interest-bearing (an inference from IIFA-60); not coded yet.
  The tag table that reads each kind is in `docs/ESTIMATES.md` §4b.

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `debt.aaoifi_30_market_cap` | Interest-bearing debt ≤ 30% of market cap | AAOIFI-21 3/4/2 | **Yes** (market-cap method) |
| `debt.albilad_30_total_assets` | Interest-bearing debt ≤ 30% of total assets | ALBILAD 505 | **Yes** (the engine's "book" method; no AAOIFI source) |
| `debt.basis_both_must_pass` | Compliant only if both the market-cap and total-assets methods pass | Owner ruling 2026-12-17 (no external source requires both) | **Yes** |
| `debt.sp_30_mcap_avg36` | < 30% of 36-month average market value of equity | SPSH | No |
| `debt.djim_30_mcap_avg24` | < 30% of 24-month average market cap | DJIM | No |
| `debt.fr_ir_30_mcap_avg12` | ≤ 30% of 12-month average market cap | FR-IR | No |
| `debt.msci_33_total_assets` | ≤ 33.33% of total assets (with MSCI's entry and exit buffers if wanted) | MSCI | No |
| `debt.msci_m_33_mcap_avg36` | ≤ 33.33% of 36-month average market cap | MSCI M-Series | No |
| `debt.yasaar_33_total_assets` | < 33.333% of total assets | FTSE-YAS | No |
| `debt.ftse_ir_33_larger_of_mcap24_total_assets` | ≤ 33% of the larger of 24-month average market cap and total assets | FTSE-IR | No |
| `debt.sc_my_33_total_assets` | < 33% of total assets; Islamic financing excluded | SC-MY | No |
| `debt.kmi_33_total_assets` | < 33% of total assets; KMI's debt definition | KMI | No |
| `debt.ojk_45_total_assets` | ≤ 45% of total assets | OJK | No |
| `debt.rajhi_33_enterprise_value` | ≤ 33% of EV (total assets if EV is lower). Not implementable until EV is defined | RAJHI | No |
| `debt.zero` | Any interest-bearing debt fails | OSAIMI; forbidders in §1 | No |
| `debt_scope.borrowings` | Loans, notes, bonds, convertibles, commercial paper and drawn credit lines; finance leases left out where the filing separates them | AAOIFI-21 3/4/2 ("loan on interest"); DJIM; FR-IR; SC-MY; OJK (none names leases) | No (the default until 2026-12-31; the profiles of these sources) |
| `debt_scope.borrowings_and_finance_leases` | Borrowings plus finance-lease liabilities | KMI brochure §1.1.1 | **Yes** (owner ruling 2026-12-31, as the stricter choice) |
| `market_cap_date.screen_date` | Market cap at the screening date | none found | No (the default until 2026-12-23) |
| `market_cap_date.statement_date` | Market cap at the balance-sheet date | AAOIFI-21 3/4/5 read with 3/4/2 (inference, not stated) | **Yes** (owner ruling 2026-12-23) |
| `market_cap_date.average_36m_month_end` | Mean of the 36 month-end market caps before the rebalancing | MSCI §2.2 (M-Series) | No (supported) |
| `market_cap_date.average_24m_daily` | Mean daily market cap over the prior 24 months | FTSE-IR §4.4 | No (supported) |
| `market_cap_date.average_12m` | Average market cap over the preceding 12 months | FR-IR §5.1 (daily or month-end not stated) | No (unsupported) |
| `market_cap_date.average_24m` / `_36m` | DJIM's 24-month and S&P's 36-month averages | DJIM; SPSH (frequency not recorded here; the PDFs refuse automated reads) | No (unsupported) |

---

## 4. Interest-bearing deposits, cash and securities

### Positions

| Source | Limit | At the limit | Denominator | What counts |
|---|---|---|---|---|
| AAOIFI-21 3/4/3 | 30% | passes ("shall not exceed") | "market capitalization of total equity" (the English is ambiguous; read with 3/4/2 it is market cap) | "interest-taking deposits, whether short-, medium- or long-term" only |
| SPSH p. 7 | 30% (cash screen restored 18 Sep 2026; absent from Sep 2023) | fails ("<") | 36-month average market value of equity | cash and deposits plus interest-bearing securities; SPFAQ (outdated) leaves out Islamic investments |
| DJIM App. A | 30% | fails | 24-month average market cap | cash plus interest-bearing securities |
| MSCI §2.2 | 33.33% (entry 30%, exit buffer 35%) | passes | total assets (M-Series: 36-month average market cap) | cash plus interest-bearing securities; Sharia-compliant instruments left out only in the countries listed in §3 |
| FTSE-YAS §4.3.2 | 33.333% | fails ("less than"); the board's opinion says "not exceed" | total assets | cash and interest-bearing items, e.g. certificates of deposit |
| FTSE-IR §4.4 | 33% | passes | as for debt | cash plus short-term interest-bearing securities |
| FR-IR §5.1 | 30% | passes | 12-month average market cap | cash, deposits and interest-bearing investments |
| SC-MY | 33% | fails | total assets | cash and cash equivalents in **conventional** accounts and instruments only |
| KMI | 33% | fails | total assets | non-compliant investments: interest-bearing deposits, conventional funds and money-market instruments, bonds, T-bills, TFCs, national savings, derivatives, and shares of non-compliant companies; Islamic deposits not counted |
| ALBILAD rule 505(3) | 30% | passes | total assets | prohibited investments |
| ALBILAD-2019 (S) | 33% | passes | total assets | prohibited investment |
| RAJHI; OJK | no test | — | — | deposits count only through the interest they earn (§5) |
| OSAIMI; forbidders in §1 | zero | — | — | any riba investment |

The open question "is all cash interest-bearing?" splits the sources:
AAOIFI-21, SC-MY, KMI and ALBILAD count only interest-bearing or conventional
holdings; SPSH, DJIM, MSCI, FTSE-YAS, FTSE-IR and FR-IR count all cash with
interest-bearing securities. AAOIFI-21 3/19 lists current accounts separately
from interest-taking deposits, as cash liquidity.

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `deposits.aaoifi_30_market_cap` | Interest-bearing deposits ≤ 30% of market cap | AAOIFI-21 3/4/3 | **Yes** (market-cap method) |
| `deposits.albilad_30_total_assets` | Prohibited investments ≤ 30% of total assets | ALBILAD 505(3) | **Yes** (the engine's "book" method) |
| `deposits.sp_30_mcap_avg36` | < 30% of 36-month average market value of equity | SPSH | No |
| `deposits.djim_30_mcap_avg24` | < 30% of 24-month average market cap | DJIM | No |
| `deposits.fr_ir_30_mcap_avg12` | ≤ 30% of 12-month average market cap | FR-IR | No |
| `deposits.msci_33_total_assets` | ≤ 33.33% of total assets | MSCI | No |
| `deposits.yasaar_33_total_assets` | < 33.333% of total assets | FTSE-YAS | No |
| `deposits.ftse_ir_33_larger_of_mcap24_total_assets` | ≤ 33% of the larger of 24-month average market cap and total assets | FTSE-IR | No |
| `deposits.sc_my_33_total_assets` | Conventional cash < 33% of total assets | SC-MY | No |
| `deposits.kmi_33_total_assets` | Non-compliant investments < 33% of total assets | KMI | No |
| `deposits.none` | No deposits test | RAJHI; OJK | No |
| `deposits.zero` | Any interest-bearing deposit or investment fails | OSAIMI; forbidders in §1 | No |
| `deposits_scope.interest_bearing_only` | Numerator is interest-bearing (conventional) deposits and securities only | AAOIFI-21 3/4/3; SC-MY; KMI; ALBILAD | No. Unsupported: filings do not split cash by whether it earns interest (`docs/ESTIMATES.md` §1) |
| `deposits_scope.cash_plus_interest_bearing_securities` | Numerator is all cash plus the securities and short-term investments held apart from cash, at the same date | SPSH; DJIM; MSCI; FTSE-YAS; FTSE-IR; FR-IR | **Yes** (owner ruling 2026-12-23; the index profiles too) |
| `deposits_scope.cash_and_equivalents` | Numerator is cash and cash equivalents only, a subset of the index providers' scope | as above | No (the default until 2026-12-23) |

---

## 5. Non-permissible income

### Positions

| Source | Limit | At the limit | Denominator | What counts |
|---|---|---|---|---|
| AAOIFI-21 3/4/4 | 5% | passes ("does not exceed") | "total income of the corporation" | income from a prohibited activity, a prohibited asset "or in some other way"; if a source is not properly disclosed, exert more effort with care and caution |
| SPSH p. 7 | 5% | fails ("<") | total business income = operating income plus all interest income | non-permissible operating income including all interest (non-operating interest was left out before 15 Sep 2023) |
| DJIM App. A | 5% | fails | total business revenue = operating revenue plus all interest income | non-permissible revenue including all interest |
| MSCI §2.1 fn. 4 | 5% | passes ("more than 5%" fails) | total income, incl. operating and non-operating interest | prohibited-activity revenue plus interest income |
| FTSE-YAS §4.3.2 | 5% | passes ("should not exceed") | total revenue | interest plus non-compliant income |
| FTSE-IR §4.4 | 5% | passes | total income | conventional interest plus non-compliant income |
| FR-IR §5.1 | 5% | passes | total income = revenue plus operating and non-operating interest | non-compliant revenue plus interest |
| SC-MY | 5% (single tier for financial years ending on or after 31 Dec 2025; 5% and 20% tiers before) | fails ("less than") | total income = revenue + other income + share of profit (SAC 281st meeting, 2024; revenue and profit before tax before that) | the listed activities, interest from conventional accounts, late-payment charges, **dividends from non-compliant investments**, rental from non-compliant activities |
| KMI | 5% | fails | gross revenue plus other income | interest, gambling, derivatives, late-payment penalties, **dividends from non-compliant companies** and other non-compliant income |
| OJK Arts. 2, 34 | 5% (10% until about Apr 2026) | passes | total operating income plus other income | interest plus non-halal income (e.g. pork, alcohol, cigarettes) |
| RAJHI | 5% | passes | total company revenue | income from interest-bearing investment, prohibited dealings, prohibited assets, or other sources |
| ALBILAD rule 505(4), 505(2) | 5% of revenue; and interest cost or other prohibited expense within 5% of total expenses | passes | total revenues; total expenses | prohibited revenue; prohibited expenses |
| OSAIMI; forbidders in §1 | no tolerance for riba income | — | — | OSAIMI purifies other doubtful income instead |

The owner's open questions, against the sources:
- **Do dividends count?** SC-MY and KMI count dividends from non-compliant
  investments. SPSH and DJIM count non-permissible investment income in their
  purification ratio. AAOIFI-21's "in some other way" is wide enough to
  include them; it does not name them.
- **Is total income revenue only?** AAOIFI-21 says "total income". Revenue
  only: RAJHI, ALBILAD, FTSE-YAS. Revenue plus interest or other income: SPSH,
  DJIM, MSCI, FTSE-IR, FR-IR, SC-MY, KMI, OJK.
- **Interest income alone as a lower bound.** No source discusses it. AAOIFI-21
  3/4/4's call for "more effort" and "due care and caution" on undisclosed
  income is the nearest text (see §9).

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `npi.aaoifi_5_total_income` | Non-permissible income ≤ 5% of total income | AAOIFI-21 3/4/4; and every source above at 5% | **Yes** |
| `npi.zero` | Any interest or prohibited income fails | forbidders in §1 | No |
| `npi_denominator.revenue` | Denominator is revenue only | RAJHI; ALBILAD; FTSE-YAS | Open question |
| `npi_denominator.revenue_plus_interest` | Revenue plus all interest income | SPSH; DJIM; FR-IR; MSCI | Open question |
| `npi_denominator.total_income` | Revenue plus other income (and share of associates' profit, in SC-MY) | SC-MY; KMI; OJK; FTSE-IR | Open question |
| `npi_scope.include_noncompliant_dividends` | Dividends from non-compliant holdings count as non-permissible income | SC-MY; KMI; SPSH and DJIM (purification ratio) | Open question |
| `npi_expense.albilad_5pct_expenses` | Interest cost ≤ 5% of total expenses, as an extra test | ALBILAD 505(2) | No |

---

## 6. Liquid assets against tangible (illiquid) assets

A share stands for a part of the company's assets (AAOIFI-21 3/1). If those
assets are mostly cash and receivables, selling the share is close to
exchanging money for money (*sarf*) or selling debts (*bay' al-dayn*), which
have their own conditions. The question is how much real, non-monetary
property ("*'ayn*") a company must hold for its shares to trade freely.

### What AAOIFI says, clause by clause

- **AAOIFI-21 3/17:** a company whose assets are only cash trades only at
  nominal value with delivery. **3/18:** one whose assets are only debts trades
  only under the rules for dealing in debts.
- **AAOIFI-21 3/19 (p. 567), the operative clause.** A company holding tangible
  assets, benefits (usufructs), cash and debts is judged by its primary asset
  and usual activity. If that activity is in tangible assets, benefits and
  rights, its shares trade without the *sarf* and debt rules, on condition that
  the total **market value** of "assets, benefits and rights should not be less
  than 30%" of total assets, the total including cash, debts owed to it,
  current accounts and bonds held. A company dealing in gold, silver or
  currencies follows *sarf*.
- **AAOIFI-21 footnote 1 to 3/1 (p. 562).** Cites the Shari'ah basis, item 18,
  for a minimum of **one third**, and calls itself an explanatory note added
  "to complete the text of the Standard".
- **AAOIFI-21 Appendix B (pp. 576–577)** holds two items side by side:
  - Debts and cash are secondary even above half of the assets, but if
    tangible assets and benefits are "less than a third", the *sarf* and debt
    rules apply.
  - The next item allows trading shares of a company whose activity is in
    goods and benefits "without regard for the percentage of debts and cash".
    Its evidence: the hadith of Ibn 'Umar on a slave sold with his wealth, the
    hadith on pollinated palms (Bukhari 2250, Muslim 1543, as the standard
    numbers them), and the maxim that the subsidiary follows the principal.
- **AAOIFI-59 section 8 (2018, PM).** The SBP copy reproduces a footnote of the
  Arabic standard saying section 8 modifies SS 21 clauses 3/18 and 3/19.
  - 8/1: an existing entity with ongoing permissible activity may be sold, or a
    share in it, without the rules of sale of debt "whatever would be the ratio
    of debts", so long as the debts arise from its business and it is not
    entirely debt. Examples given: shares of joint-stock companies "including
    Islamic banks".
  - 8/2/2–8/2/3: for a separated pool that is not an operating business (a
    portfolio or sukuk), tangible assets above 50%, never below 33% after
    issue. (The SBP annotation reads 8/2/2 as at least 33%.)
  - Not checked against AAOIFI's own Arabic or English text.

### The International Islamic Fiqh Academy

- **IIFA-188, Fifth, 5.3 (2012):** where money and debts follow the tangible assets, benefits
  and economic activity, the security trades "irrespective of the ratio" of debts and money.
  Where they do not, the majority decides. 5.5 left the criteria for later study.
- **IIFA-226 (2018), those criteria:** the subordination of 5.3 needs a working business that
  stays in existence throughout (Second; Shares, 3). For a pool that is only shared ownership
  of funds, physical properties and usufructs must be over 50% (Third). Shares of a company
  whose assets are still only money wait until 10% of its capital has become fixed
  (Shares, 2). Token physical assets may not be added to create a majority (Fourth).
- Neither gives a 30% minimum, defines "rights", or rules on finance leases or on companies
  that borrow or deposit at interest.

So the Academy and AAOIFI-59 8/1 set no minimum for an operating company, and AAOIFI-21 3/19
sets 30%. The default keeps the stricter 30% (owner instruction 2026-12-31).

AAOIFI's own texts give **30% (3/19), one third (footnote and basis), and no
minimum for an operating company (basis, second item; SS 59 8/1)**.

### Other positions

| Source | Rule | Numerator | Denominator | Value basis |
|---|---|---|---|---|
| USMANI p. 144 (the Hanafi example runs to p. 145) | three views reported: illiquid assets at least 51% (the majority takes the ruling of the whole); or 33%; or (Hanafi) any amount that is not negligible, provided the share price is more than the liquid assets it represents (equal is not enough) | illiquid assets | total assets | not stated |
| KMI brochure §1.1.1; PSX page | illiquid assets ≥ 25%; and share price ≥ net liquid assets per share (the PSX FAQ says "greater than", which is strict) | inventory, work in progress, PP&E, stores and spares, stock-in-trade | total assets | book |
| MSCI §2.2 | receivables plus cash ≤ 70% (entry 46%); 33.33% until Apr 2025 | receivables plus cash | total assets | book |
| MSCI M-Series | receivables plus cash ≤ 49% (entry 46%) | same | 36-month average market cap | market |
| FTSE-YAS §4.3.2 | receivables plus cash < 50% | same | total assets | book |
| FR-IR §5.1 | cash, deposits and receivables ≤ 67% | same | total assets | book |
| SPSH | none since 15 Sep 2023 (receivables < 49% of 36-month market value before) | — | — | — |
| DJIM | none since 17 Mar 2023 (receivables < 33% of 24-month market cap before) | — | — | — |
| FTSE-IR; SC-MY; RAJHI; ALBILAD 505; OJK | no test | — | — | — |

What counts differs:
- AAOIFI-21 3/19 counts "assets, benefits and rights", which takes in
  usufructs (right-of-use) and rights, not only physical assets.
- KMI counts only physical illiquid assets.
- MSCI, FTSE-YAS and FR-IR cap the liquid side instead, so everything that is
  not cash or receivables, intangibles included, counts as non-liquid.
- The owner's ruling (2026-12-17) counts physical assets only: PP&E,
  inventory, right-of-use and other physical assets. Intangibles do not count.

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `tangible_min.aaoifi_clause_30` | Tangible assets, benefits and rights ≥ 30% of total assets | AAOIFI-21 3/19 | **Yes** (owner ruling 2026-12-23) |
| `tangible_min.aaoifi_basis_one_third` | ≥ exactly 1/3 | AAOIFI-21 fn. 1 to 3/1; Appendix B; USMANI (one view) | No (near it, 0.3333, until 2026-12-23) |
| `tangible_min.usmani_majority_51` | Illiquid assets ≥ 51% | USMANI (one view) | No |
| `tangible_min.kmi_25` | Illiquid assets ≥ 25% | KMI | No |
| `tangible_min.none_operating_company` | No minimum for an operating company with a permissible business that is not entirely cash or debt | AAOIFI-59 8/1 (PM); IIFA-188 Fifth 5.3; IIFA-226 Second and Shares 3; AAOIFI-21 Appendix B second item; USMANI (Hanafi view) | No |
| `price_vs_liquid_assets.kmi` | Fails if the share price is below net liquid assets per share (total assets − illiquid assets − liabilities, per share) | KMI | No |
| `price_vs_liquid_assets.usmani_hanafi` | Fails unless the share price is more than the liquid assets per share | USMANI pp. 144–145 (Hanafi view) | No |
| `liquid_max.msci_70_total_assets` | Receivables plus cash ≤ 70% of total assets | MSCI | No |
| `liquid_max.yasaar_50_total_assets` | Receivables plus cash < 50% of total assets | FTSE-YAS | No |
| `liquid_max.fr_ir_67_total_assets` | Cash, deposits and receivables ≤ 67% of total assets | FR-IR | No |
| `liquid_max.msci_m_49_mcap_avg36` | Receivables plus cash ≤ 49% of 36-month average market cap | MSCI M-Series | No |
| `tangible_scope.physical_only` | Numerator: PP&E, inventory, right-of-use and other physical assets | Owner ruling 2026-12-17; KMI (close) | **Yes** |
| `tangible_scope.assets_benefits_rights` | Numerator: all non-monetary assets, intangibles and rights included | AAOIFI-21 3/19 | No |
| `tangible_value.market` | Assets at market value | AAOIFI-21 3/19 | No (open question) |
| `tangible_value.book` | Assets at book value | ALBILAD p. 155 (for its ratios generally); MSCI, FTSE-YAS, FR-IR, KMI in practice | **Yes** |

---

## 7. Does a ratio exactly at the limit pass?

No source argues the point; it follows from each text's wording.

| Source | Wording | Exactly at the limit |
|---|---|---|
| AAOIFI-21 3/4/2–3/4/4 | "does not exceed", "shall not exceed" | passes |
| AAOIFI-21 3/19; fn. 1 to 3/1 | "should not be less than" | passes |
| RAJHI; ALBILAD 505; OJK | not exceed / not more than | passes |
| MSCI §2.2.1 | kept while ratios "do not exceed" the threshold; fail if one "exceeds" it | passes |
| MSCI §2.1; FTSE-IR §4.3.1 (revenue) | "more than 5%" excludes | passes |
| FTSE-IR §4.4; FR-IR §5.1 | "exceeds" fails; "should not exceed" | passes |
| SPSH; DJIM | "<"; "must be less than" | fails |
| SC-MY | "must be less than" | fails |
| KMI | "less than" (debt, investments, income); "at least" / "greater than or equal to" (illiquid assets, price vs net liquid assets) | fails for ratios; passes for minimums |
| FTSE-YAS ground rules §4.3.2 | "less than" (debt, cash, receivables); "should not exceed" (income) | fails for ratios; passes for income |
| FTSE-YAS board opinion | "less than" (debt, receivables); "should not exceed" (cash) | inconsistent with its own ground rules on cash |
| USMANI (Hanafi view) | price "more than" the liquid assets | fails |

### Variants

| Variant id | What it does in the screen | Sources | Owner default |
|---|---|---|---|
| `at_limit.passes` | A maximum passes when not exceeded; a minimum passes when met | AAOIFI-21; RAJHI; ALBILAD; MSCI; FTSE-IR; FR-IR; OJK | **Yes** (owner ruling 2026-12-17) |
| `at_limit.fails` | Strict comparison: a value exactly at the limit fails | SPSH; DJIM; SC-MY; KMI (ratios); FTSE-YAS (ratios) | No |

A profile that copies one methodology should take that methodology's own
comparators, as above, rather than one global setting.

---

## 8. Purification

### What is purified

- **All prohibited income attributable to the share.** AAOIFI-21 3/4/6/2: the
  prohibited income "specific to the share whether or not the profits have
  been distributed" and whether the company made a profit or a loss. 3/4/6/4:
  total prohibited income ÷ number of shares × shares held. ALBILAD rule 537
  (p. 161) and RAJHI say the same. ALBILAD rule 536: if the company has itself
  purified, the holder need not. OSAIMI publishes an amount per share in SAR.
- **A proportion of the dividend.** USMANI pp. 143–144: if 5% of income is from
  interest, 5% of the dividend goes to charity. MSCI §2.3 applies (prohibited
  revenue plus interest) ÷ total income to reinvested dividends. SPSH and DJIM
  publish dividends × non-permissible income ÷ total income, saying it "is not
  a compliance ratio". KMI (PSX FAQ) gives dividend × non-compliant income ÷
  total revenue. FTSE-YAS states "purification of dividends at 5%" with no
  formula.

### Capital gains

- AAOIFI-21 does not mention them: the duty attaches to whoever holds the
  share at the end of the financial period (3/4/6/1).
- USMANI pp. 145–146 reports two views. Gains need purifying because the price
  may reflect interest-derived assets; or they do not, because no part of the
  price can be assigned to interest. He calls the second "not without force"
  but prefers purifying gains as "more precautious and far from doubts", and
  more equitable between unit-holders in an open-ended fund. It may be done at
  an average interest percentage.
- SC-MY (FAQ, 2013 revision): for shares reclassified as non-compliant,
  dividends and capital gains received in the grace period may be kept. Its
  general disposal rule (gains above the reclassification-date price go to
  charity) is known only from a fund prospectus (S).
- LAJNAH 8996: a holder of *forbidden* shares sells, keeps only his capital,
  and gives the rest away. This is exit from a prohibited holding, not
  purification of a compliant one.

### Who purifies, and when

- AAOIFI-21 3/4/6/1: the owner at the end of the financial period, payable when
  the statements come out. One who sells before the end of the period owes
  nothing. 3/4/6/3: brokers and
  agents need not purify their fees. 3/4/6/6: an institution trading for itself
  or managing funds purifies; an intermediary must tell its client how.
- ALBILAD p. 155: the owner on the day the profit falls due, the day of the
  general assembly.
- An Al Rajhi rule reported in an IslamOnline article (S): the owner when the
  statements are issued. The article criticises this (one can sell the day
  before and buy back) and reports a proposal to pro-rate by the holding period,
  with no formula. A day-count method attributed to OSAIMI's calculator is
  reported only on forums (S).
- No standard-setter read pro-rates by days held.

### Where it goes

- AAOIFI-21 3/4/6/5: it may not be used "in any way whatsoever", "even if
  this is through the payment of taxes". SS 21 does not name recipients.
- ALBILAD p. 162: no use that brings the payer material or moral benefit, such
  as taxes, fees or sponsorship in its name.
- USMANI pp. 143–144, MSCI §2.3, SPFAQ: to charity.
- DARIFTA 4059 (haram money in general): to the poor and needy or public
  interests of Muslims; the reward belongs to the original owner, not the
  payer.
- That it is not *sadaqah* in the payer's name and does not count as zakat is
  reported only by secondary sources (S). No IIFA resolution on recipients was
  found.

### When the amount is unknown

- ALBILAD rule 538 (p. 161): estimate 5% of the market rate of return for
  portfolios of mixed shares, and **30%** of revenues the company did not
  disclose. The page image reads 30%; IslamQA 383342 quotes the same rule as
  3%. Unresolved.
- RAJHI: estimate cautiously and consult experts.
- IBN-UTH (S): if the riba proportion is unknown, give half the profit away as
  a precaution.
- Owner ruling 2026-12-17: no amount and no lower bound; status `unknown`.

### Variants

| Variant id | What it does | Sources | Owner default |
|---|---|---|---|
| `purification_base.prohibited_income_per_share` | Total prohibited income ÷ shares outstanding × shares held, whether or not dividends are paid | AAOIFI-21 3/4/6/2, 3/4/6/4; ALBILAD 537; RAJHI | **Yes** (`wash_amount_per_share`) |
| `purification_base.dividend_ratio` | Dividend received × non-permissible income ÷ total income | USMANI; MSCI; SPSH; DJIM; KMI | Reported beside it (`wash_percentage`) |
| `purification_gains.none` | Capital gains are not purified | AAOIFI-21 (silent; duty tied to period end); USMANI (first view, "not without force") | **Yes** |
| `purification_gains.average_interest_pct` | Capital gains purified at the average interest percentage | USMANI pp. 145–146 (preferred) | No |
| `purification_trigger.held_at_period_end` | Due from whoever holds at the end of the financial period | AAOIFI-21 3/4/6/1 | **Yes** (implicitly) |
| `purification_trigger.held_at_agm` | Due from whoever holds on the general-assembly day | ALBILAD p. 155 | No |
| `purification_trigger.pro_rata_days` | Pro-rated by days held in the period | proposal reported only (S) | No (to be offered as an option, 2026-12-23; no primary source) |
| `purification_unknown.no_amount` | Unknown prohibited income gives no amount | Owner ruling 2026-12-17 | **Yes** |
| `purification_unknown.albilad_estimate` | Undisclosed revenue estimated at ALBILAD's rate (30% as printed) | ALBILAD 538 (conflict noted) | No |

---

## 9. Old, estimated and unknown data

### What the texts say

- **AAOIFI-21:**
  - 3/4 starts from prohibition; permission is an exemption whose conditions
    must be shown to hold.
  - 3/4/4: undisclosed income calls for more effort, "giving due care and
    caution".
  - 3/4/5: percentages come from "the last budget or verified financial
    position".
  - 3/4/8: the rules must hold throughout the holding, and "If the rules
    cannot be applied, it is obligatory to give up such investment."
- **ALBILAD pp. 154–156:**
  - The reference is the audited annual statements; quarterly statements are
    for monitoring.
  - Terms such as bank facilities, bonds and bank commissions count as
    prohibited dealings unless shown otherwise.
  - Ambiguous items are judged from the notes and by asking the company.
  - Undisclosed revenue: make the effort and lean to precaution.
- **RAJHI:** use the latest statements, annual, quarterly or monthly, audited
  or not. If something is undisclosed, make the effort, erring on the side of
  precaution.
- **OSAIMI:** December year-end statements; undisclosed items are treated with
  precaution.
- **Index providers:**
  - MSCI §2: securities without sufficient financial information are
    "considered non-compliant"; it uses the latest annual and interim filings.
  - SPSH p. 7: the latest statement of any period, preferring the annual,
    which is more likely to be audited.
  - SC-MY: the latest annual audited statements.
  - KMI: 31 Dec and 30 Jun accounts.
  - OJK: issuers' electronic reports.
- **Review frequency:** monthly (SPSH); quarterly (DJIM, MSCI, FTSE-YAS,
  FTSE-IR, FR-IR); twice a year (SC-MY, KMI, OJK); yearly (OSAIMI).
- **No source read sets a maximum statement age.** The owner's 18 months
  (2026-12-17) is the owner's own rule.

### Maxims

- **Certainty is not removed by doubt.** MAJALLA art. 4 (with arts. 5, 8 and
  10 on presumed continuity); SUYUTI vol. 1, with the hadith in Muslim on not
  leaving prayer over a doubt.
- **The default in things is permissibility.** SUYUTI vol. 1 gives it as the
  Shafi'i position and reports that for Abu Hanifa the default is prohibition
  until evidence permits. For mixed companies AAOIFI-21 3/4 states the default
  as prohibition.
- **When lawful and unlawful combine, the unlawful prevails.** SUYUTI vol. 1
  reports it as weak as a hadith, but sound as a rule per Ibn al-Subki.
- ***Leave what makes you doubt for what does not*** (Tirmidhi 2518; graded
  sahih by al-Albani; Tirmidhi's own grading not verified). LAJNAH 6823 cites
  it: when in doubt about riba in a company, do not invest.

### Variants

| Variant id | What it does | Sources | Owner default |
|---|---|---|---|
| `unknown_data.not_compliant` | A screen that cannot be computed never yields compliant (`insufficient_data`); one failed screen is `non_compliant` whatever else is missing | AAOIFI-21 3/4, 3/4/8; MSCI §2; LAJNAH 6823 (abstain when in doubt) | **Yes** |
| `unknown_data.assume_permissible` | An undisclosed item is presumed absent | the default-permissibility maxim (SUYUTI, Shafi'i position). No screening source adopts it | No |
| `estimates.stricter_only` | An estimate may be used only where it can only make the verdict stricter | ALBILAD p. 156 (presumption against bank facilities etc.) and ALBILAD 538 lean this way; not stated as such | No (owner ruling 2026-12-23: stay unknown) |
| `unclear_figures.decide_from_range` | A figure that provably lies within a range is checked at both ends: the worst passing passes, the best failing fails, anything between is unknown | Owner ruling 2026-12-30; no external source | **Yes** |
| `unclear_figures.stay_unknown` | An unclear figure leaves its check unknown, whatever its range | Owner ruling 2026-12-23 (the default until 2026-12-30) | No |
| `undisclosed_interest.stay_unknown` | Interest income a filing does not give is unknown, not 0 | Owner ruling 2026-12-17; no external source | No (the default until 2026-12-31) |
| `undisclosed_interest.fed_rates` | Estimated from its balance sheets and the Federal Reserve's monthly rates; can pass, never fail | Owner ruling 2026-12-31; no external source | No (`owner_lenient`) |
| `undisclosed_interest.fed_rates_doubled` | The same, doubled as a margin | Owner ruling 2026-12-31; no external source | **Yes** |
| `income_period.year_to_date` | With no annual report yet, income is the actual year to date of the latest 10-Q, at least six months, never scaled up | Owner ruling 2026-12-31; RAJHI, SPSH and MSCI read the latest statements of any period | **Yes** |
| `income_period.annual_only` | Income is unknown until the first annual report | The behaviour until 2026-12-31; SC-MY, ALBILAD and OSAIMI read annual statements only | No |
| `statements.latest_any_period` | Latest statements of any period, audited or not | RAJHI; SPSH; MSCI | No |
| `statements.latest_annual_audited` | Latest audited annual statements only | SC-MY; ALBILAD; OSAIMI | Unclear: the SEC source reads both 10-K and 10-Q facts |
| `statement_age.max_18_months` | Statements older than 18 months give `insufficient_data` | Owner ruling 2026-12-17; no external source | **Yes** |

---

## 10. Share classes with unequal rights

**Owner ruling 2026-12-31, coded for 0.6.0:** classes count as equal without a hand-checked
weight when the annual report gives one earnings per share over the shares of all of them
(`equal_classes`; ASC 260-10-45-60 asks for one per class when their rights to profit differ).
Open question: an Up-C's class B has votes but no right to the profit, yet its owners hold the rest
of the business. No scholarly source read says whether the market cap should include them, so the
owner keeps the market cap unknown until one is found.
Open question: a cover page that lists preferred shares beside the common ones (BRKR, GSAT). The
sources below say whether preferred shares may be issued or held, not whether they count in the market
cap the debt limit is measured against. Leaving them out gives the smaller market cap, the stricter
side. Until the owner decides, the market cap stays unknown.

- **AAOIFI-21 2/6 (p. 561), cross-referring to SS 12 item 4/1/2/14:** not
  permissible to issue preference shares with financial priority "at the time
  of liquidation or the distribution of profits". Extra procedural or
  administrative features, "like voting rights", are permitted. The basis cites
  IIFA-63.
- **IIFA-63, First, clause 6 (P):** the same: no shares with financial
  privileges (guaranteed capital or profit, priority in liquidation or
  dividends); privileges in procedural or administrative matters are allowed.
- **Index providers:** FR-IR §5.1.3 treats all preferred shares as
  non-compliant; FTSE-IR rule 4.4 allows no fixed-income preferred shares; DJIM
  admits every listed share class; KMI counts *issued* preference shares as
  debt; SPFAQ (outdated) uses the main class's price for multi-class market
  caps.
- **Not found:** any source on non-voting ordinary shares, tracking stocks, or
  how to split prohibited income across classes for purification.
  AAOIFI-21 3/4/6/4 divides by "the number of shares" without distinguishing
  classes.
- **Inference, not a quoted ruling:** classes that differ only in votes (e.g.
  dual-class common) are acceptable under 2/6. A class with dividend or
  liquidation priority would not be.

### Variants

| Variant id | What it does | Sources | Owner default |
|---|---|---|---|
| `preferred_shares.exclude` | Preferred shares themselves are not screened as compliant | AAOIFI-21 2/6; IIFA-63 cl. 6; FR-IR; FTSE-IR (fixed-income) | No (not implemented) |
| `issued_preferred.count_as_debt` | A company's issued preference shares count as interest-bearing debt | KMI brochure §1.1.1 | No (open question on debt items) |
| `share_count.equal_weight` | Purification per share treats every share alike | AAOIFI-21 3/4/6/4 read literally | **Yes** (headline) |
| `share_count.economic_weight` | Each class weighted by its economic rights | Owner ruling 2026-12-17; no external source | Reported beside it |

---

## 11. Other decision points found

- **Buffers before a status change.** SPSH and DJIM keep a member that
  breaches a limit by no more than 2 points until three consecutive breaches.
  MSCI has entry levels below the limit and an exit band to 35% (three consecutive reviews above the limit fail). FTSE-YAS
  changes status only after two quarters outside 31.667–35%. AAOIFI-21 3/4/8
  has none: the conditions must hold throughout. Variants: `buffer.none`
  (owner default), `buffer.sp_2pt_3_periods`, `buffer.msci_entry_exit`,
  `buffer.yasaar_band_2q`.
- **Selling a holding that stops complying.**
  - AAOIFI-21 3/4/8: give up the investment.
  - RAJHI: sell promptly if the purchase capital has been recovered, nothing
    deducted from the price. Otherwise wait until price plus purified dividends
    reaches it. RAJHI-2024 (S) capped the wait at 90 days.
  - ALBILAD p. 146 (funds): sell within 90 days if capital has been recovered,
    otherwise within a year.
  - KMI (PSX FAQ): sell at once if the price is at or above cost and keep the
    gain; otherwise hold until cost.
  - SC-MY (S): sell within a month; dividends and gains after the
    reclassification date go to charity.
  - These are advice to the holder, not part of the verdict.
- **Investor duties outside the screen.** The investor objects to interest
  dealings at the general meeting (USMANI condition 2; ALBILAD 505). RAJHI
  limits mixed shares to need. Report text, not verdict.
- **The English text of AAOIFI-21 2/1** contradicts itself on impermissible
  objectives (§2). Check the Arabic before citing it.

---

## Where the sources disagree (summary)

1. **Whether mixed companies are allowed at all.** AAOIFI, Usmani, the Saudi
   bank boards, regulators and index providers allow them under limits. IIFA
   (Resolution 63's default, never relaxed), the Saudi Permanent Committee, Ibn
   Baz, MWL (S), IslamQA and al-Usaimi's "pure" list do not.
2. **Debt and deposits limits:** 30% (AAOIFI, S&P, DJIM, FR-IR, Albilad 2013)
   against 33% (MSCI, FTSE, SC-MY, KMI, Al Rajhi now) and 45% (OJK, for now).
   Denominators: current market cap (AAOIFI), averaged market cap over 12, 24
   or 36 months, total assets, or enterprise value. Several limits moved in
   2023–2026; read each provider's current text.
3. **What counts as deposits:** interest-bearing only (AAOIFI, SC-MY, KMI,
   Albilad) or all cash with interest-bearing securities (the index providers).
4. **Non-permissible income:** 5% everywhere now, but over revenue, revenue
   plus interest, or total income. Dividends from non-compliant holdings are
   counted by SC-MY and KMI.
5. **Tangible assets:** AAOIFI itself says 30% (3/19), one third (footnote and
   basis), and no minimum for operating companies (basis; SS 59 8/1), as the Fiqh Academy also
   holds (IIFA-188, IIFA-226). Others:
   51% or 33% or none (Usmani's three views), 25% (KMI), a cap on liquid
   assets of 49–70% (MSCI, FTSE-YAS, FR-IR), or nothing (S&P, DJIM, FTSE-IR,
   SC-MY, Saudi boards). AAOIFI uses market value; the owner uses book value and
   physical assets only.
6. **At the limit:** passes for AAOIFI, the Saudi boards, MSCI, IdealRatings
   and OJK. Fails for S&P, DJIM, SC-MY, KMI and FTSE-YAS ratios.
7. **Purification:** all prohibited income per share whatever is distributed
   (AAOIFI, Albilad, Al Rajhi) against a share of dividends (Usmani, index
   providers, KMI). Capital gains: not required (AAOIFI's period-end rule)
   against preferred (Usmani). No primary source pro-rates by days held.
8. **Sector lists** differ on defense, hotels, music, cinema, advertising,
   non-halal food, card networks and Islamic banks (table in §2).
