# Data-quality report: SOLUTION

Produced by `solutions/experienced/01_load_and_checks.py` (31 of 31 checks pass).

## Integrity

| Check | Result |
|---|---|
| Row counts | sales 918,843 · costs 82,112 · customers 55,500 · products 72 · channels 5 · countries 35 · promotions 503 · times 1,826 · demographics 4,500 |
| Duplicate primary keys (7 tables) | 0 |
| Sales pointing to an unknown customer / product / channel / promotion / day | 0 / 0 / 0 / 0 / 0 |
| Rows after joining everything into `sales_enriched` | 918,843 (nothing lost or duplicated) |
| Total `AMOUNT_SOLD` | $98,205,831.21 |

## Issues and decisions

| ID | Issue (measured) | Decision | Impact |
|---|---|---|---|
| DQ-01 | `sales.csv` lines end with trailing spaces, so DuckDB detects `AMOUNT_SOLD` as `VARCHAR` | `CAST(TRIM(amount_sold) AS DECIMAL(10,2))` while loading | Without it, `SUM()` fails with a type error |
| DQ-02 | `QUANTITY_SOLD` = 1 on all rows | Units = rows | "Units sold" adds no new information |
| DQ-03 | `PROMO_ID` 999 = "NO PROMOTION" on 96.6% of rows; 1 promotion has placeholder dates of 9999-01-01 | `has_promotion = promo_id <> 999`; never use the placeholder dates | Promotion analysis covers only 3.4% of rows |
| DQ-04 | 2,804 sales rows ($366,554.96) have no matching cost row | Profit only for the 916,039 costed rows (same as Oracle's `PROFITS` view); `profit` is NULL otherwise | Profit is $20.12 M; margins are calculated on costed rows only |
| DQ-05 | Marital status missing for 17,506 customers; income level for 41 | `'unknown'` in `customers_clean` | Keep all customers |
| DQ-06 | `CUST_SRC_ID`, `CUST_EFF_TO` empty for all 55,500 customers | Dropped in `customers_clean` | None |
| DQ-07 | Only 7,059 of 55,500 customers have any sale | Report buyers and customers separately | "Spend per customer" would be misleading |
| DQ-08 | Catalog channel has no sales; Middle East total is $903.83 | Left out of channel / region insights | Avoids "0%" and tiny-base percentages |
| DQ-09 | `HOUSEHOLD_SIZE` values: 1, 2, 3, 4-5, 6-8, 9+ (text) | Treated as a category | Cannot be averaged |
| DQ-10 | 4,295 comments, 44 unique texts | Label the unique texts, then join the labels back | 44 AI calls instead of 4,295 |
