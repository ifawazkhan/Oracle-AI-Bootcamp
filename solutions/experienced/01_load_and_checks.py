"""Day 1 (experienced) - SOLUTION: load Oracle's SH data into DuckDB, fix types, check quality.

    python solutions/experienced/01_load_and_checks.py

Creates outputs/sh.duckdb with:
  * the 9 raw tables (AMOUNT_SOLD fixed from text to DECIMAL)
  * views customers_clean, profits (same logic as Oracle's PROFITS view) and sales_enriched
    (one wide row per sale: the "semantic layer" the Day 4 assistant writes SQL against)
Prints every data-quality check (DQ-xx) and exits with code 1 if any check fails.
"""
import sys
from pathlib import Path

import duckdb

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA, OUT = ROOT / "data" / "oracle_sh", ROOT / "outputs"
OUT.mkdir(exist_ok=True)
TABLES = ["sales", "costs", "customers", "products", "channels", "countries",
          "promotions", "times", "supplementary_demographics"]

con = duckdb.connect(str(OUT / "sh.duckdb"))
for t in TABLES:
    con.execute(f"CREATE OR REPLACE TABLE {t} AS SELECT * FROM read_csv_auto('{(DATA / f'{t}.csv').as_posix()}')")


def one(sql):
    # fetchall() finishes the result; DuckDB 2.x refuses new work while a fetchone() result is open
    return con.execute(sql).fetchall()[0][0]


# DQ-01: every sales.csv line ends with trailing spaces, so AMOUNT_SOLD is detected as text
amount_type_raw = one("SELECT data_type FROM information_schema.columns "
                      "WHERE table_name = 'sales' AND column_name = 'AMOUNT_SOLD'")
con.execute("""CREATE OR REPLACE TABLE sales AS
    SELECT * REPLACE (CAST(TRIM(amount_sold) AS DECIMAL(10, 2)) AS amount_sold) FROM sales""")

# DQ-05 / DQ-06: missing marital status becomes 'unknown'; two always-empty columns are dropped
con.execute("""CREATE OR REPLACE VIEW customers_clean AS
    SELECT * EXCLUDE (cust_src_id, cust_eff_to)
             REPLACE (COALESCE(cust_marital_status, 'unknown') AS cust_marital_status,
                      COALESCE(cust_income_level, 'unknown') AS cust_income_level)
    FROM customers""")

# DQ-04: Oracle's PROFITS view is an inner join, so sales without a cost row drop out
con.execute("""CREATE OR REPLACE VIEW profits AS
    SELECT s.*, c.unit_cost, c.unit_price,
           c.unit_cost * s.quantity_sold                 AS total_cost,
           s.amount_sold - c.unit_cost * s.quantity_sold AS profit
    FROM sales s JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")

# One wide, friendly table for analysis and for AI-written SQL (profit is NULL when cost is missing)
con.execute("""CREATE OR REPLACE VIEW sales_enriched AS
    SELECT s.time_id, year(s.time_id) AS year, month(s.time_id) AS month,
           s.prod_id, p.prod_name, p.prod_subcategory, p.prod_category,
           s.channel_id, ch.channel_desc, ch.channel_class,
           s.promo_id, pr.promo_name, s.promo_id <> 999 AS has_promotion,
           s.cust_id, cu.cust_gender, cu.cust_year_of_birth, cu.cust_income_level, cu.cust_marital_status,
           co.country_name, co.country_subregion, co.country_region,
           s.quantity_sold, s.amount_sold, c.unit_cost,
           s.amount_sold - c.unit_cost * s.quantity_sold AS profit
    FROM sales s
    JOIN products p USING (prod_id)
    JOIN channels ch USING (channel_id)
    JOIN promotions pr USING (promo_id)
    JOIN customers_clean cu USING (cust_id)
    JOIN countries co ON co.country_id = cu.country_id
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")

KEYS = {"customers": "cust_id", "products": "prod_id", "channels": "channel_id", "countries": "country_id",
        "promotions": "promo_id", "times": "time_id", "supplementary_demographics": "cust_id"}
FOREIGN = {"customers": "cust_id", "products": "prod_id", "channels": "channel_id",
           "promotions": "promo_id", "times": "time_id"}

checks = [
    ("rows: sales", one("SELECT COUNT(*) FROM sales"), 918843),
    ("rows: costs", one("SELECT COUNT(*) FROM costs"), 82112),
    ("rows: customers", one("SELECT COUNT(*) FROM customers"), 55500),
    ("rows: sales_enriched (no sale lost in joins)", one("SELECT COUNT(*) FROM sales_enriched"), 918843),
    ("total amount_sold", float(one("SELECT SUM(amount_sold) FROM sales")), 98205831.21),
    *[(f"duplicate {k} in {t}", one(f"SELECT COUNT(*) - COUNT(DISTINCT {k}) FROM {t}"), 0) for t, k in KEYS.items()],
    *[(f"sales with unknown {k}", one(f"SELECT COUNT(*) FROM sales ANTI JOIN {t} USING ({k})"), 0)
      for t, k in FOREIGN.items()],
    ("DQ-01 AMOUNT_SOLD type in the raw file", amount_type_raw, "VARCHAR"),
    ("DQ-02 rows where quantity_sold != 1", one("SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1"), 0),
    ("DQ-03 % of sales with no promotion (999)",
     one("SELECT ROUND(100 * AVG((promo_id = 999)::INT), 1) FROM sales"), 96.6),
    ("DQ-03 promotions with placeholder year 9999",
     one("SELECT COUNT(*) FROM promotions WHERE year(promo_begin_date) = 9999"), 1),
    ("DQ-04 sales rows with no cost row",
     one("SELECT COUNT(*) FROM sales ANTI JOIN costs USING (prod_id, time_id, promo_id, channel_id)"), 2804),
    ("DQ-04 sales amount with no cost row",
     float(one("SELECT SUM(amount_sold) FROM sales ANTI JOIN costs USING (prod_id, time_id, promo_id, channel_id)")),
     366554.96),
    ("DQ-05 customers missing marital status",
     one("SELECT COUNT(*) FROM customers WHERE cust_marital_status IS NULL"), 17506),
    ("DQ-05 customers missing income level",
     one("SELECT COUNT(*) FROM customers WHERE cust_income_level IS NULL"), 41),
    ("DQ-06 empty values in CUST_SRC_ID + CUST_EFF_TO",
     one("SELECT COUNT(*) FILTER (WHERE cust_src_id IS NULL) + COUNT(*) FILTER (WHERE cust_eff_to IS NULL) "
         "FROM customers"), 111000),
    ("DQ-07 customers who bought something", one("SELECT COUNT(DISTINCT cust_id) FROM sales"), 7059),
    ("DQ-08 sales rows in the Catalog channel",
     one("SELECT COUNT(*) FROM sales JOIN channels USING (channel_id) WHERE channel_desc = 'Catalog'"), 0),
    ("DQ-08 Middle East sales amount",
     float(one("SELECT SUM(amount_sold) FROM sales_enriched WHERE country_region = 'Middle East'")), 903.83),
    ("DQ-09 HOUSEHOLD_SIZE values (text ranges)",
     one("SELECT string_agg(DISTINCT household_size, ',' ORDER BY household_size) FROM supplementary_demographics"),
     "1,2,3,4-5,6-8,9+"),
    ("DQ-10 comments / unique comments",
     "{} / {}".format(*con.execute("SELECT COUNT(comments), COUNT(DISTINCT comments) "
                                   "FROM supplementary_demographics").fetchall()[0]), "4295 / 44"),
]

failed = 0
for name, got, expected in checks:
    ok = got == expected
    failed += not ok
    print(f"{'OK ' if ok else 'BAD'}  {name}: {got}" + ("" if ok else f"   (expected {expected})"))

print(con.sql("SELECT COUNT(*) AS costed_rows, ROUND(SUM(profit) / 1e6, 2) AS profit_m, "
              "ROUND(100 * SUM(profit) / SUM(amount_sold), 1) AS margin_pct FROM profits").df().to_string(index=False))
con.close()
print(f"\n{len(checks) - failed}/{len(checks)} checks passed -> {OUT / 'sh.duckdb'}")
sys.exit(1 if failed else 0)
