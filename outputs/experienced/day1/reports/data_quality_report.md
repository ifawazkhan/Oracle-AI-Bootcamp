# Data-quality report: Oracle SH in MySQL (Experienced Day 1)

**Database:** MySQL 9, schema `oracle_sh`, loaded from the 9 kit CSV files.
**Rebuild:** `.venv/bin/python experienced/mysql/build_and_check.py`. One command loads the data, fixes DQ-01, creates the views and runs **32 checks**. Result: **32/32 OK** (see [build_and_check_output.txt](build_and_check_output.txt)).
**Notebook:** [01_mysql_load_and_checks.ipynb](../notebook/01_mysql_load_and_checks.ipynb), where every query is explained.

## The 10 quirks

| ID | Table.column | What is wrong (with numbers) | How I found it (SQL) | Decision | Impact on results |
|---|---|---|---|---|---|
| DQ-01 | `sales.amount_sold` | Loaded as text, `varchar(64)`: every value has trailing spaces (54 characters for `1232.16`) | `DESCRIBE sales;` · `SELECT CONCAT('[', amount_sold, ']'), LENGTH(amount_sold) FROM sales LIMIT 1;` | `UPDATE sales SET amount_sold = TRIM(amount_sold)`, then `ALTER TABLE sales MODIFY amount_sold DECIMAL(10,2)`, done in the load script | The text total was 98205831.21**002497** (floating-point error). Now it's exactly **$98,205,831.21** |
| DQ-02 | `sales.quantity_sold` | Always 1 (0 rows ≠ 1) | `SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1;` | Units sold = number of rows | Volume metrics are just `COUNT(*)` |
| DQ-03 | `sales.promo_id`, `promotions` | `promo_id = 999` ("NO PROMOTION") on 887,837 sales (**96.6%**); its dates are 9999-01-01 | `SELECT COUNT(*) FROM sales WHERE promo_id = 999;` · `SELECT * FROM promotions WHERE promo_id = 999;` | Keep the rows; `sales_enriched.has_promotion` = 0/1; never use the 9999 dates | Promotion analysis covers only 3.4% of sales |
| DQ-04 | `sales` ↔ `costs` | **2,804** sales (**$366,554.96**) have no matching cost row | `NOT EXISTS (SELECT 1 FROM costs c WHERE c.prod_id = s.prod_id AND c.time_id = s.time_id AND c.promo_id = s.promo_id AND c.channel_id = s.channel_id)` | `profits` = inner join (like Oracle's view); `sales_enriched` = LEFT JOIN, so profit is NULL there | Profit is known for 916,039 rows: **$20.12 M**, a **20.6%** margin |
| DQ-05 | `customers.cust_marital_status`, `cust_income_level` | Missing for **17,506** and **41** customers | `SELECT COUNT(*) FROM customers WHERE cust_marital_status IS NULL;` | `COALESCE(..., 'unknown')` in `customers_clean`; data type unchanged | Missing groups appear as "unknown" instead of disappearing |
| DQ-06 | `customers.cust_src_id`, `cust_eff_to` | 100% empty (111,000 NULLs = 2 × 55,500) | `SELECT SUM(cust_src_id IS NULL) + SUM(cust_eff_to IS NULL) FROM customers;` | Left out of `customers_clean` | None: they had no data |
| DQ-07 | `customers` vs `sales` | Only **7,059** of 55,500 customers ever bought something | `SELECT COUNT(DISTINCT cust_id) FROM sales;` | Report **buyers (7,059)** as the customer base | "Per customer" numbers use 7,059, not 55,500 |
| DQ-08 | `channels`, `countries` | Catalog channel: **0** sales; Middle East region: **$903.83** in total | `... WHERE ch.channel_desc = 'Catalog'` · `... WHERE co.country_region = 'Middle East'` | Mention them, but leave them out of rankings and % comparisons | Avoids misleading percentages for tiny groups |
| DQ-09 | `supplementary_demographics.household_size` | Text ranges: 1, 2, 3, 4-5, 6-8, 9+ | `SELECT DISTINCT household_size FROM supplementary_demographics ORDER BY 1;` | Treat it as a category (GROUP BY), never average it | No fake "average household size" |
| DQ-10 | `supplementary_demographics.comments` | **4,295** comments but only **44** unique texts | `SELECT COUNT(comments), COUNT(DISTINCT comments) FROM supplementary_demographics;` | Day 3: classify the 44 unique texts once, then join the labels back | About 100× fewer AI calls |

## Integrity checks (all OK)
- **Row counts:** sales 918,843 · costs 82,112 · customers 55,500 · sales_enriched 918,843 (no sale lost or duplicated by the joins)
- **Duplicate primary keys:** 0 in all 7 lookup tables (customers, products, channels, countries, promotions, times, supplementary_demographics)
- **Orphan foreign keys:** 0 sales with an unknown cust_id, prod_id, channel_id, promo_id or time_id

## Control totals after cleaning

| Check | Expected | Mine | OK? |
|---|---|---|---|
| Sales rows | 918,843 | 918,843 | ✅ |
| Total `amount_sold` | $98,205,831.21 | $98,205,831.21 | ✅ |
| Buyers | 7,059 | 7,059 | ✅ |
| Profit (profits view) | $20.12 M on 916,039 rows | $20.12 M on 916,039 rows | ✅ |

## Views created
| View | What it is | Rows |
|---|---|---|
| `customers_clean` | customers without the empty columns; NULLs shown as 'unknown' | 55,500 |
| `profits` | sales with a cost row, plus `unit_cost`, `total_cost`, `profit` (like Oracle's PROFITS view) | 916,039 |
| `sales_enriched` | one wide row per sale: year/month, product, channel, promotion, customer, country, profit. The Day 2 analyses and Day 4 assistant (InsightDock) query this | 918,843 |

## MySQL notes (differences from the kit's DuckDB version)
DuckDB `ANTI JOIN` → `NOT EXISTS` · `SELECT * EXCLUDE/REPLACE` → an explicit column list · `string_agg` → `GROUP_CONCAT` · `COUNT(*) FILTER (WHERE …)` → `SUM(condition)`.
In Workbench, `UPDATE` on every row needs `SET SQL_SAFE_UPDATES = 0` (error 1175 otherwise); the script doesn't need it.
