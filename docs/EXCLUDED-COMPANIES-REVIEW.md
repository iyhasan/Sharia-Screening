# Companies excluded by name: owner review sheet

As of 2026-12-17. File: `sharia_screener/data/excluded_companies.json`. Ruling:
"Sector coverage" (2026-12-17) in `docs/OWNER-DECISIONS.md` and on the
Methodology Rule "Prohibited activity exclusion".

A listed company is `non_compliant` (`prohibited_activity`) whatever SIC code or
industry label it carries. It is matched by SEC CIK or by ticker, and the result
names the entry, its reason and its sources. Entries marked `proposed` already
exclude (the list can only make the screen stricter). To sign one off, change
`status` to `approved`; to reject one, delete it.

## Card networks (named in the ruling: approved)

| Company | Ticker | CIK | Why listed by name |
|---|---|---|---|
| Visa Inc. | V | 1403161 | SEC SIC 7389 (Business Services, NEC) is too broad to classify |
| Mastercard Inc | MA | 1141391 | SEC SIC 7389 |
| American Express Co | AXP | 4962 | SEC SIC 6199 (Finance Services) is mixed |

Yahoo files all three under "Credit Services", which is now prohibited too.

## Weapons contributing to genocide (proposed: please rule)

The agent's research. Every source was read; CIKs were checked against SEC's
`company_tickers.json` on 2026-12-17. Context for all of them: the UN Commission
of Inquiry concluded that Israel committed genocide in Gaza (A/HRC/60/CRP.3,
16 Sep 2025, https://digitallibrary.un.org/record/4089577). The Commission names
no company. Amnesty International reached the same conclusion: MDE 15/8668/2024,
5 Dec 2024, https://www.amnesty.org/en/documents/mde15/8668/2024/en/. See also
the ICJ order of 26 Jan 2024, South Africa v. Israel:
https://www.icj-cij.org/sites/default/files/case-related/192/192-20240126-ord-01-00-en.pdf

| Company | Ticker | CIK | What the sources name | Sources | Ruling |
|---|---|---|---|---|---|
| Lockheed Martin Corp | LMT | 936468 | Leads the F-35 programme; its F-35 and F-16 aircraft are integral to the bombardment of Gaza | A/HRC/59/23 paras 30-34 [1]; OHCHR 20 Jun 2024 [2] | ☐ approve ☐ remove |
| Elbit Systems Ltd | ESLT | 1027664 | Weaponry and drones used in Gaza; the report says the genocide has been profitable for Elbit | A/HRC/59/23 paras 31, 33, 35 [1] | ☐ approve ☐ remove |
| Boeing Co | BA | 12927 | GBU-39 bombs and JDAM kits used in strikes that killed civilians. Most of its revenue is civil aircraft. | HRW 7 Aug 2025 [3]; Amnesty 5 Dec 2023 [4]; OHCHR [2] | ☐ approve ☐ remove |
| Caterpillar Inc | CAT | 18230 | D9 bulldozers, weaponised by Israel, used in mass demolitions in Gaza. It makes machinery, not arms. | A/HRC/59/23 para 45 [1]; OHCHR [2] | ☐ approve ☐ remove |

Sources:

1. UN Special Rapporteur, "From economy of occupation to economy of genocide",
   A/HRC/59/23, 2 July 2025.
   https://documents.un.org/doc/undoc/gen/g25/094/40/pdf/g2509440.pdf
2. OHCHR press release, "States and companies must end arms transfers to Israel
   immediately or risk responsibility for human rights violations", 20 June 2024.
   It names BAE Systems, Boeing, Caterpillar, General Dynamics, Lockheed Martin,
   Northrop Grumman, Oshkosh, Rheinmetall, Rolls-Royce Power Systems, RTX and
   ThyssenKrupp.
   https://www.ohchr.org/en/press-releases/2024/06/states-and-companies-must-end-arms-transfers-israel-immediately-or-risk
3. Human Rights Watch, "Gaza: Israeli School Strikes Magnify Civilian Peril",
   7 Aug 2025.
   https://www.hrw.org/news/2025/08/07/gaza-israeli-school-strikes-magnify-civilian-peril
4. Amnesty International, "US-made munitions killed 43 civilians in two
   documented Israeli air strikes in Gaza", 5 Dec 2023.
   https://www.amnesty.org/en/latest/news/2023/12/israel-opt-us-made-munitions-killed-43-civilians-in-two-documented-israeli-air-strikes-in-gaza/

## Considered, not proposed

| Company | Ticker | Why not proposed |
|---|---|---|
| General Dynamics | GD | Gaza: only the OHCHR press release's list, with no product named. Yemen: HRW (2 Sep 2018) traced a bomb part to GD and calls the strike an apparent war crime. |
| RTX Corp | RTX | Gaza: only the OHCHR list. Yemen: Raytheon bombs were used in coalition strikes that HRW (2016) and Amnesty (2019, 2022) call unlawful or possible war crimes. |
| Northrop Grumman | NOC | Only the OHCHR list. |
| Oshkosh | OSK | Only the OHCHR list. |
| Palantir | PLTR | A/HRC/59/23 para 42: "reasonable grounds to believe" it supplied AI for battlefield decisions. Software, and hedged wording. |
| Leonardo DRS | DRS | A/HRC/59/23 para 45: its subsidiary RADA partnered on weaponising the D9. Indirect. |
| Microsoft, Alphabet, Amazon, IBM, HPE, HP | | A/HRC/59/23 paras 38-41: cloud, AI and biometric systems. Not weapons. |
| L3Harris, Smith & Wesson, Sturm Ruger | LHX, SWBI, RGR | No UN, ICJ, Amnesty or HRW source names them. |

Myanmar (A/HRC/42/CRP.3, 2019, Annex VI) and Sudan (Amnesty 2024 and 2025):
none of the arms suppliers named there is listed in the US.

## Questions

1. Approve, change or remove each proposed entry above.
2. Does "contribute to genocide and similar" cover non-weapons products used as
   weapons (Caterpillar) and companies whose arms business is a minority of
   revenue (Boeing)?
3. Should Yemen war-crime findings (GD, RTX) count as "similar"?
4. Should the proposed entries exclude before you approve them (as now)?
