"""Experienced Day 1 (MySQL) - rebuild the whole database in ONE command and check its quality.

    .venv/bin/python experienced/mysql/build_and_check.py

1. Loads the 9 CSV files into MySQL (load_sh_to_mysql.py), amount_sold still raw text (DQ-01).
2. Fixes DQ-01 in the load step: TRIM the spaces, then make amount_sold DECIMAL(10,2).
3. Creates the views customers_clean, profits and sales_enriched.
4. Runs every data-quality check (DQ-01 ... DQ-10 + row counts + keys) and prints OK / BAD.
Exits with code 1 if any check fails. No manual steps: Workbench is only for exploring.
"""
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent))
import load_sh_to_mysql as loader  # noqa: E402

COST_KEY = ("c.prod_id = s.prod_id AND c.time_id = s.time_id "
            "AND c.promo_id = s.promo_id AND c.channel_id = s.channel_id")

VIEWS = {
    # DQ-05 / DQ-06: missing values become 'unknown'; the two always-empty columns are left out
    "customers_clean": """
        SELECT cust_id, cust_first_name, cust_last_name, cust_gender, cust_year_of_birth,
               COALESCE(cust_marital_status, 'unknown') AS cust_marital_status,
               cust_street_address, cust_postal_code, cust_city, cust_state_province, country_id,
               cust_main_phone_number, COALESCE(cust_income_level, 'unknown') AS cust_income_level,
               cust_credit_limit, cust_email
        FROM customers""",
    # DQ-04: like Oracle's PROFITS view, an inner join, so sales without a cost row drop out
    "profits": f"""
        SELECT s.*, c.unit_cost, c.unit_price,
               c.unit_cost * s.quantity_sold                 AS total_cost,
               s.amount_sold - c.unit_cost * s.quantity_sold AS profit
        FROM sales s JOIN costs c ON {COST_KEY}""",
    # One wide row per sale: what Day 2 analyses and the Day 4 assistant (InsightDock) query.
    # LEFT JOIN costs keeps all 918,843 sales; profit is NULL for the 2,804 without a cost row.
    "sales_enriched": f"""
        SELECT s.time_id, YEAR(s.time_id) AS year, MONTH(s.time_id) AS month,
               s.prod_id, p.prod_name, p.prod_subcategory, p.prod_category,
               s.channel_id, ch.channel_desc, ch.channel_class,
               s.promo_id, pr.promo_name, s.promo_id <> 999 AS has_promotion,
               s.cust_id, cu.cust_gender, cu.cust_year_of_birth, cu.cust_income_level, cu.cust_marital_status,
               co.country_name, co.country_subregion, co.country_region,
               s.quantity_sold, s.amount_sold, c.unit_cost,
               s.amount_sold - c.unit_cost * s.quantity_sold AS profit
        FROM sales s
        JOIN products p         ON p.prod_id = s.prod_id
        JOIN channels ch        ON ch.channel_id = s.channel_id
        JOIN promotions pr      ON pr.promo_id = s.promo_id
        JOIN customers_clean cu ON cu.cust_id = s.cust_id
        JOIN countries co       ON co.country_id = cu.country_id
        LEFT JOIN costs c       ON {COST_KEY}""",
}

KEYS = {"customers": "cust_id", "products": "prod_id", "channels": "channel_id", "countries": "country_id",
        "promotions": "promo_id", "times": "time_id", "supplementary_demographics": "cust_id"}
FOREIGN = {"customers": "cust_id", "products": "prod_id", "channels": "channel_id",
           "promotions": "promo_id", "times": "time_id"}
NO_COST = f"FROM sales s WHERE NOT EXISTS (SELECT 1 FROM costs c WHERE {COST_KEY})"


def main():
    loader.main()                                       # 1. raw load (amount_sold = text with spaces)
    engine = create_engine(loader.url(loader.DATABASE))

    with engine.begin() as con:
        one = lambda q: con.execute(text(q)).scalar()  # noqa: E731
        type_query = ("SELECT column_type FROM information_schema.columns WHERE table_schema = DATABASE() "
                      "AND table_name = 'sales' AND column_name = 'amount_sold'")
        raw_type = one(type_query)

        # 2. DQ-01 fix in the load step (UPDATE without a key is fine here: no Workbench safe-update mode)
        con.execute(text("UPDATE sales SET amount_sold = TRIM(amount_sold)"))
        con.execute(text("ALTER TABLE sales MODIFY amount_sold DECIMAL(10,2)"))

        # 3. views (customers_clean first: sales_enriched reads it)
        for name, body in VIEWS.items():
            con.execute(text(f"CREATE OR REPLACE VIEW {name} AS {body}"))

        # 4. checks: (name, what we got, what is expected)
        checks = [
            ("rows: sales", one("SELECT COUNT(*) FROM sales"), 918843),
            ("rows: costs", one("SELECT COUNT(*) FROM costs"), 82112),
            ("rows: customers", one("SELECT COUNT(*) FROM customers"), 55500),
            ("rows: sales_enriched (no sale lost in joins)", one("SELECT COUNT(*) FROM sales_enriched"), 918843),
            ("total amount_sold", float(one("SELECT SUM(amount_sold) FROM sales")), 98205831.21),
            *[(f"duplicate {k} in {t}", one(f"SELECT COUNT(*) - COUNT(DISTINCT {k}) FROM {t}"), 0)
              for t, k in KEYS.items()],
            *[(f"sales with unknown {k}",
               one(f"SELECT COUNT(*) FROM sales s WHERE NOT EXISTS (SELECT 1 FROM {t} x WHERE x.{k} = s.{k})"), 0)
              for t, k in FOREIGN.items()],
            ("DQ-01 amount_sold type as loaded (text)", raw_type, "varchar(64)"),
            ("DQ-01 amount_sold type after the fix", one(type_query), "decimal(10,2)"),
            ("DQ-02 rows where quantity_sold != 1", one("SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1"), 0),
            ("DQ-03 % of sales with no promotion (999)",
             float(one("SELECT ROUND(100 * AVG(promo_id = 999), 1) FROM sales")), 96.6),
            ("DQ-03 promotions with placeholder year 9999",
             one("SELECT COUNT(*) FROM promotions WHERE YEAR(promo_begin_date) = 9999"), 1),
            ("DQ-04 sales rows with no cost row", one(f"SELECT COUNT(*) {NO_COST}"), 2804),
            ("DQ-04 sales amount with no cost row", float(one(f"SELECT SUM(s.amount_sold) {NO_COST}")), 366554.96),
            ("DQ-05 customers missing marital status",
             one("SELECT COUNT(*) FROM customers WHERE cust_marital_status IS NULL"), 17506),
            ("DQ-05 customers missing income level",
             one("SELECT COUNT(*) FROM customers WHERE cust_income_level IS NULL"), 41),
            ("DQ-06 empty values in cust_src_id + cust_eff_to",
             int(one("SELECT SUM(cust_src_id IS NULL) + SUM(cust_eff_to IS NULL) FROM customers")), 111000),
            ("DQ-07 customers who bought something", one("SELECT COUNT(DISTINCT cust_id) FROM sales"), 7059),
            ("DQ-08 sales rows in the Catalog channel",
             one("SELECT COUNT(*) FROM sales s JOIN channels ch ON ch.channel_id = s.channel_id "
                 "WHERE ch.channel_desc = 'Catalog'"), 0),
            ("DQ-08 Middle East sales amount",
             float(one("SELECT SUM(amount_sold) FROM sales_enriched WHERE country_region = 'Middle East'")), 903.83),
            ("DQ-09 household_size values (text ranges)",
             one("SELECT GROUP_CONCAT(DISTINCT household_size ORDER BY household_size) "
                 "FROM supplementary_demographics"), "1,2,3,4-5,6-8,9+"),
            ("DQ-10 comments / unique comments",
             "{} / {}".format(*con.execute(text("SELECT COUNT(comments), COUNT(DISTINCT comments) "
                                                "FROM supplementary_demographics")).one()), "4295 / 44"),
        ]
        profit = con.execute(text("SELECT COUNT(*), ROUND(SUM(profit) / 1e6, 2), "
                                  "ROUND(100 * SUM(profit) / SUM(amount_sold), 1) FROM profits")).one()

    print()
    failed = 0
    for name, got, expected in checks:
        ok = got == expected
        failed += not ok
        print(f"{'OK ' if ok else 'BAD'}  {name}: {got}" + ("" if ok else f"   (expected {expected})"))
    print(f"\nprofits view: {profit[0]:,} rows · profit ${profit[1]} M · margin {profit[2]}%")
    print(f"{len(checks) - failed}/{len(checks)} checks passed -> MySQL database `{loader.DATABASE}`")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
