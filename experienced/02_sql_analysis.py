"""Day 2 (experienced) - STARTER: SQL analysis.

    python experienced/02_sql_analysis.py      (run 01_load_and_checks.py first)

TODO (see the bootcamp plan, Day 2):
  1. Monthly sales with a year-to-date running total (window function).
  2. Profit margin by category on its own (which category is weakest?).
  3. Save every result to outputs/analysis/*.csv.
  4. Build a one-page dashboard (matplotlib 2x3 grid or Streamlit) with 6 KPIs (key metrics) -> outputs/analysis/dashboard.png
  5. Write a one-page memo for management with 5 insights (template: course/04_Insights_Report_TEMPLATE.md).
"""
from pathlib import Path

import duckdb

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True)


def show(sql):
    print(con.sql(sql).df().to_string(index=False), "\n")


# 1. Year-on-year growth
show("""SELECT year(time_id) AS yr, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m,
       ROUND(100 * (SUM(amount_sold) / LAG(SUM(amount_sold)) OVER (ORDER BY year(time_id)) - 1), 1) AS yoy_pct
FROM sales GROUP BY yr ORDER BY yr""")

# 2. Best-selling product in each year
show("""SELECT year(s.time_id) AS yr, p.prod_name, ROUND(SUM(s.amount_sold) / 1e6, 2) AS sales_m
FROM sales s JOIN products p USING (prod_id)
GROUP BY yr, p.prod_name
QUALIFY RANK() OVER (PARTITION BY year(s.time_id) ORDER BY SUM(s.amount_sold) DESC) = 1
ORDER BY yr""")

# 3. Profit margin by category and channel
show("""SELECT p.prod_category, ch.channel_desc, ROUND(SUM(f.profit) / 1e6, 2) AS profit_m,
       ROUND(100 * SUM(f.profit) / SUM(f.amount_sold), 1) AS margin_pct
FROM profits f JOIN products p USING (prod_id) JOIN channels ch USING (channel_id)
GROUP BY ALL ORDER BY margin_pct DESC""")

# 4. Promotion vs no promotion
show("""SELECT CASE WHEN promo_id = 999 THEN 'No promotion' ELSE 'Promotion' END AS promo,
       COUNT(*) AS sales_rows, ROUND(AVG(amount_sold), 2) AS avg_ticket,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_rows
FROM sales GROUP BY promo""")

# 5. RFM segments for the 7,059 buyers
show("""WITH rfm AS (
    SELECT cust_id, MAX(time_id) AS last_buy, COUNT(*) AS freq, SUM(amount_sold) AS spend
    FROM sales GROUP BY cust_id),
scored AS (
    SELECT *, NTILE(4) OVER (ORDER BY last_buy, cust_id) AS r, NTILE(4) OVER (ORDER BY freq, cust_id) AS f,
              NTILE(4) OVER (ORDER BY spend, cust_id) AS m      -- cust_id breaks ties so results repeat
    FROM rfm)
SELECT CASE WHEN r + f + m >= 10 THEN 'Champions' WHEN r + f + m >= 7 THEN 'Loyal'
            WHEN r >= 3 THEN 'Promising' ELSE 'At risk' END AS segment,
       COUNT(*) AS customers, ROUND(SUM(spend) / 1e6, 2) AS spend_m
FROM scored GROUP BY segment ORDER BY spend_m DESC""")

# 6. Affinity-card holders vs others (4,500 surveyed customers)
show("""SELECT d.affinity_card, COUNT(DISTINCT d.cust_id) AS surveyed,
       COUNT(DISTINCT s.cust_id) AS buyers,
       ROUND(COALESCE(SUM(s.amount_sold), 0) / COUNT(DISTINCT d.cust_id), 2) AS spend_per_surveyed
FROM supplementary_demographics d LEFT JOIN sales s USING (cust_id)
GROUP BY ALL ORDER BY 1""")

# TODO 1-4
