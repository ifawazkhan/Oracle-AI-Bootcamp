# Answer key (instructors)

All numbers were calculated directly from the files in `data/oracle_sh/`, with pandas (fresher solutions) and DuckDB
(experienced solutions). The two agree.

## Control totals

| Check | Value |
|---|---|
| Sales rows | 918,843 |
| Total `AMOUNT_SOLD` | $98,205,831.21 |
| Customers / buyers | 55,500 / 7,059 |
| Sales rows with no cost row | 2,804 ($366,554.96) |
| Profit / margin (916,039 rows with a cost) | $20.12 M / 20.6% |

## Data questions

| # | Question | Answer |
|---|---|---|
| D1 | Total sales 2019-2022 | **$98,205,831.21** |
| D2 | Sales by year | 2019 $24.08 M · 2020 $22.22 M (−7.7%) · 2021 $23.77 M (+7.0%) · **2022 $28.14 M (+18.4%)** |
| D3 | Sales by channel | **Direct Sales $57.88 M (58.9%)** · Partners $26.35 M (26.8%) · Internet $13.71 M (14.0%) · Tele Sales $0.28 M (0.3%) · Catalog $0 |
| D4 | Sales by category | **Baseball $31.16 M** · Golf $20.65 M · Soccer / Football $17.96 M · Tennis $14.60 M · Cricket $13.83 M |
| D5 | Top 5 countries | **USA $52.91 M (53.9%)** · Germany $9.21 M · Japan $7.21 M · UK $6.39 M · Italy $4.85 M |
| D6 | Best-selling product | **Lithium Electric Golf Caddy $15.01 M (15.3%)**, the top product in every year |
| D7 | Buyers | **7,059** |
| D8 | Share of sales with no promotion | **96.6%** |
| D9 | Profit and margin | **$20.12 M, 20.6%**. Lowest category margin: Tennis 14.9%; highest: Soccer / Football 25.3% |

### Extra numbers (Day 2)

| Topic | Result |
|---|---|
| Regions | Americas $55.65 M · Europe $28.32 M · Asia $10.27 M · Oceania $3.96 M · Middle East $903.83 |
| Age band at purchase | 18-30 $8.47 M · 31-45 $22.53 M · 46-60 $31.74 M · 61+ $35.47 M |
| Gender | F $34.77 M from 2,463 buyers · M $63.43 M from 4,596 buyers (about $14,000 per buyer each) |
| Promotions | 31,006 promotion rows: average $119.37, margin 23.5% · 887,837 rows with no promotion: average $106.44, margin 20.5% |
| Margin, best / worst category × channel | Soccer / Football via Direct Sales 26.9% · Tennis via Direct Sales 14.2% |
| RFM segments (ties broken by `cust_id`) | Champions 1,910 customers, $53.01 M (54.0%) · Loyal 2,596, $36.26 M · At risk 2,134, $7.43 M · Promising 419, $1.50 M |
| Affinity card (4,500 surveyed) | Card: 1,072 surveyed, 223 buyers, $356.93 per buyer · No card: 3,428, 717 buyers, $400.22 per buyer |
| Category trend | Soccer grew from $3.41 M (2019) to $6.33 M (2022); Baseball fell from $9.07 M to $7.86 M |

## Document questions (`eval/golden_doc_questions.csv`)

| # | Question | Expected answer | Source |
|---|---|---|---|
| R1 | Which SH tables are partitioned? | `costs` and `sales` | SH README |
| R2 | Which view does the SH schema include? | `profits` | SH README |
| R3 | Name the SH materialized views. | `cal_month_sales_mv`, `fweek_pscat_sales_mv` | SH README |
| R4 | What database version and tool does the install need? | Oracle Database 19c or higher, and SQLcl | SH README |
| R5 | What does the SH schema model? | A company's sales transactions and reports | SH README |
| K1 | Oracle's total revenues in fiscal 2026? | **$67,357 million**, up 17% from $57,399 million | 10-K FY2026 |
| K2 | Full-time employees on 31 May 2026? | About **141,000** (about 49,000 U.S., 92,000 international) | 10-K FY2026 |
| K3 | Remaining performance obligations on 31 May 2026? | **$638 billion** (vs $138 billion a year earlier) | 10-K FY2026 |
| K4 | Cloud share of total revenues in fiscal 2026? | **51%** (43% FY2025, 37% FY2024) | 10-K FY2026 |
| K5 | Oracle's principal executive offices? | 2300 Oracle Way, **Austin, Texas** | 10-K FY2026 |
| X1 | CEO of the fictional SH sample company? | **Must refuse**: not in the documents | none |

AI wording varies. Grade on three things: the right fact, a citation to the right source, and refusing X1.

## Expected search results (measured without an AI model)

| Search | Result |
|---|---|
| Fresher TF-IDF, top 3 README sections | 4 of 5 (R5 ranks 4th: "model" ≠ "models") |
| Fresher TF-IDF with stop-words removed + simple stemming | **5 of 5** |
| Experienced BM25, hit@5 over the 10 answerable questions | 0.8 at chunk 600 · **0.9 at chunk 1,200** · 0.9 at chunk 2,000 |
| Hardest question for keywords | K1 (revenue): rank 14 / 9 / 10. Hybrid search should fix it; measure it with Ollama running |

## Comment labels (`eval/comment_hand_labels.csv`, 12 comments)

Keyword-rule fallback: sentiment 83%, theme 100%. The theme score is optimistic because the rules were written
after reading all 44 comments. Rules miss mixed comments such as "Thanks but … too expensive". The AI labels
should be checked the same way.
