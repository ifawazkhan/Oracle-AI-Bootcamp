"""Day 2 (experienced) - SOLUTION: SQL analysis + a one-page dashboard.

    python solutions/experienced/02_sql_analysis.py      (run 01_load_and_checks.py first)

Writes every result to outputs/analysis/*.csv and the dashboard to outputs/analysis/dashboard.png.
"""
from pathlib import Path

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
OUT = ROOT / "outputs" / "analysis"
OUT.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True)

QUERIES = {
    "kpis": """
        SELECT ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m, ROUND(SUM(profit) / 1e6, 2) AS profit_m,
               ROUND(100 * SUM(profit) / SUM(amount_sold) FILTER (WHERE profit IS NOT NULL), 1) AS margin_pct,
               COUNT(DISTINCT cust_id) AS buyers, COUNT(*) AS sales_rows
        FROM sales_enriched""",
    "yoy": """
        SELECT year, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m,
               ROUND(100 * (SUM(amount_sold) / LAG(SUM(amount_sold)) OVER (ORDER BY year) - 1), 1) AS yoy_pct
        FROM sales_enriched GROUP BY year ORDER BY year""",
    "monthly_running_total": """
        SELECT date_trunc('month', time_id) AS month, ROUND(SUM(amount_sold) / 1e6, 3) AS sales_m,
               ROUND(SUM(SUM(amount_sold)) OVER (PARTITION BY year(time_id) ORDER BY date_trunc('month', time_id)) / 1e6, 2)
                   AS ytd_sales_m
        FROM sales GROUP BY month, year(time_id) ORDER BY month""",
    "best_product_per_year": """
        SELECT year, prod_name, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m,
               ROUND(100 * SUM(amount_sold) / SUM(SUM(amount_sold)) OVER (PARTITION BY year), 1) AS share_pct
        FROM sales_enriched GROUP BY year, prod_name
        QUALIFY RANK() OVER (PARTITION BY year ORDER BY SUM(amount_sold) DESC) = 1
        ORDER BY year""",
    "channel_share": """
        SELECT channel_desc, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m,
               ROUND(100 * SUM(amount_sold) / SUM(SUM(amount_sold)) OVER (), 1) AS share_pct
        FROM sales_enriched GROUP BY channel_desc ORDER BY sales_m DESC""",
    "margin_category_channel": """
        SELECT prod_category, channel_desc, ROUND(SUM(profit) / 1e6, 2) AS profit_m,
               ROUND(100 * SUM(profit) / SUM(amount_sold), 1) AS margin_pct
        FROM sales_enriched WHERE profit IS NOT NULL
        GROUP BY prod_category, channel_desc ORDER BY margin_pct DESC""",
    "margin_category": """
        SELECT prod_category, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m, ROUND(SUM(profit) / 1e6, 2) AS profit_m,
               ROUND(100 * SUM(profit) / SUM(amount_sold), 1) AS margin_pct
        FROM sales_enriched WHERE profit IS NOT NULL GROUP BY prod_category ORDER BY margin_pct""",
    "promotions": """
        SELECT CASE WHEN has_promotion THEN 'Promotion' ELSE 'No promotion' END AS promo,
               COUNT(*) AS sales_rows, ROUND(AVG(amount_sold), 2) AS avg_ticket,
               ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_rows,
               ROUND(100 * SUM(profit) / SUM(amount_sold) FILTER (WHERE profit IS NOT NULL), 1) AS margin_pct
        FROM sales_enriched GROUP BY promo""",
    "rfm_segments": """
        WITH rfm AS (
            SELECT cust_id, MAX(time_id) AS last_buy, COUNT(*) AS freq, SUM(amount_sold) AS spend
            FROM sales GROUP BY cust_id),
        scored AS (
            SELECT *, NTILE(4) OVER (ORDER BY last_buy, cust_id) AS r, NTILE(4) OVER (ORDER BY freq, cust_id) AS f,
                      NTILE(4) OVER (ORDER BY spend, cust_id) AS m
            FROM rfm)
        SELECT CASE WHEN r + f + m >= 10 THEN 'Champions' WHEN r + f + m >= 7 THEN 'Loyal'
                    WHEN r >= 3 THEN 'Promising' ELSE 'At risk' END AS segment,
               COUNT(*) AS customers, ROUND(SUM(spend) / 1e6, 2) AS spend_m,
               ROUND(100 * SUM(spend) / SUM(SUM(spend)) OVER (), 1) AS spend_share_pct
        FROM scored GROUP BY segment ORDER BY spend_m DESC""",
    "affinity_card": """
        SELECT d.affinity_card, COUNT(DISTINCT d.cust_id) AS surveyed, COUNT(DISTINCT s.cust_id) AS buyers,
               ROUND(100 * COUNT(DISTINCT s.cust_id) / COUNT(DISTINCT d.cust_id), 1) AS buyer_pct,
               ROUND(SUM(s.amount_sold) / NULLIF(COUNT(DISTINCT s.cust_id), 0), 2) AS spend_per_buyer
        FROM supplementary_demographics d LEFT JOIN sales s USING (cust_id)
        GROUP BY d.affinity_card ORDER BY d.affinity_card""",
    "top_countries": """
        SELECT country_name, country_region, ROUND(SUM(amount_sold) / 1e6, 2) AS sales_m
        FROM sales_enriched GROUP BY ALL ORDER BY sales_m DESC LIMIT 5""",
}

results = {}
for name, sql in QUERIES.items():
    results[name] = con.sql(sql).df()
    results[name].columns = results[name].columns.str.lower()   # CSV headers arrive in UPPER case
    results[name].to_csv(OUT / f"{name}.csv", index=False)
    print(f"\n## {name}\n{results[name].to_string(index=False)}")

k = results["kpis"].iloc[0]
fig, ax = plt.subplots(2, 3, figsize=(18, 9))
fig.suptitle(rf"Oracle SH sales 2019-2022  |  Sales \${k.sales_m} M  |  Profit \${k.profit_m} M ({k.margin_pct}% margin)"
             f"  |  {int(k.buyers):,} buyers", fontsize=15, fontweight="bold")

yoy = results["yoy"]
ax[0, 0].bar(yoy["year"].astype(str), yoy["sales_m"], color="#38bdf8")
ax[0, 0].set_title("Sales by year ($ M)")
for x, (v, g) in enumerate(zip(yoy["sales_m"], yoy["yoy_pct"])):
    ax[0, 0].text(x, v + 0.3, f"{v}" + ("" if g != g else f"\n{g:+.1f}%"), ha="center", fontsize=9)

monthly = results["monthly_running_total"]
ax[0, 1].plot(monthly["month"], monthly["sales_m"], color="#a78bfa")
ax[0, 1].set_title("Monthly sales ($ M)")
ax[0, 1].xaxis.set_major_locator(mdates.YearLocator())
ax[0, 1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

ch = results["channel_share"].iloc[::-1]
ax[0, 2].barh(ch["channel_desc"], ch["share_pct"], color="#f472b6")
ax[0, 2].set_title("Channel share of sales (%)")

mc = results["margin_category"]
ax[1, 0].barh(mc["prod_category"], mc["margin_pct"], color="#34d399")
ax[1, 0].set_title("Profit margin by category (%)")

rfm = results["rfm_segments"]
ax[1, 1].bar(rfm["segment"], rfm["spend_m"], color="#fb923c")
ax[1, 1].set_title("Spend by RFM segment ($ M)")

tc = results["top_countries"].iloc[::-1]
ax[1, 2].barh(tc["country_name"], tc["sales_m"], color="#facc15")
ax[1, 2].set_title("Top 5 countries ($ M)")

for a in ax.flat:
    a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(rect=(0, 0, 1, 0.95))
plt.savefig(OUT / "dashboard.png", dpi=120)
print(f"\nSaved {len(results)} CSV files and dashboard.png to {OUT}")
