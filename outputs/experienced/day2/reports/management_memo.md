# Memo: SH sales 2019–2022, what happened and what to do

**To:** SH leadership · **From:** *your name* · **Period:** 2019–2022 · **Data:** Oracle Sales History (SH) in MySQL, 918,843 sales

## Headline
2022 was a **record year: $28.14 M (+18.4%)** at a healthy **20.6% margin**. But the business leans on a few things: **1,910 "Champion" buyers bring in 54% of sales**, one country (USA, 53.9%), one channel (Direct Sales, 58.9%) and one product (a golf caddy).

![Dashboard](../charts/dashboard.png)

## Key numbers

| Metric | Value | Source (query → CSV) |
|---|---|---|
| Total sales | $98.21 M (918,843 sales, 7,059 buyers) | `kpis` |
| Best year (growth) | 2022: $28.14 M (+18.4% vs 2021) | `yoy` |
| Biggest channel (share) | Direct Sales: $57.88 M (58.9%) | `channel_share` |
| Biggest category | Baseball: $30.82 M of costed sales | `margin_category` |
| Profit and margin | $20.12 M · 20.6% | `kpis` |

## Five insights
Each one follows the same pattern: **what happened · by how much · why it matters · what to do next.**

1. **A quarter of buyers bring in more than half the money.** RFM scoring splits the 7,059 buyers into groups. The 1,910 **Champions** (27%) bring in **$53.0 M (54%)**, and with the Loyal group, 91%. Another **2,134 buyers are "At risk"**: they used to buy but have stopped recently. Losing a few Champions would hurt far more than gaining many small buyers. **Next:** run a VIP programme for Champions, and a win-back campaign for At-risk buyers.

2. **Sales recovered to a record.** Sales fell 7.7% in 2020 ($24.08 M → $22.22 M), then grew +7.0% and **+18.4% to $28.14 M in 2022**. Monthly sales climb steadily through 2022 (from about $2.1 M to $2.5 M a month). **Next:** plan 2023 on the 2022 run-rate, and find out what drove the climb.

3. **Big sales ≠ big profit: Tennis is the weak spot.** Margins range from **25.3% (Soccer)** down to **14.9% (Tennis)**. Baseball is the biggest category ($30.8 M) but only average (20.8%). The worst combination is **Tennis through Direct Sales (14.2%)**; the best is Soccer through Direct Sales (26.9%). **Next:** review Tennis pricing and costs, and push high-margin Soccer.

4. **Promotions are rare, but they look profitable.** Only **3.4%** of sales use a promotion, yet those sales have a **12% bigger ticket** ($119.37 vs $106.44) and a **higher margin (23.5% vs 20.5%)**. **Next:** run a controlled promotion test. Today's numbers show correlation, not cause.

5. **The loyalty (affinity) card doesn't lift spending.** Among the 4,500 surveyed customers, card holders are **no more likely to buy** (20.8% vs 20.9%) and spend **less per buyer** ($356.93 vs $400.22). **Next:** review what the card offers before spending more on it. The sample is small (223 card-holding buyers).

## Risks to watch
- **Concentration:** USA = $52.91 M (53.9%), about 6× Germany; Direct Sales = 58.9%; the Lithium Electric Golf Caddy is the #1 product **every year**, although its share fell from 22.7% (2019) to 12.3% (2022).
- **Dead or blind channels:** Catalog has **$0** sales; Tele Sales has **no cost data at all**, so its profit is unknown.

## Limitations
- **Profit covers 916,039 of 918,843 sales.** 2,804 sales ($366,555) have no cost row: **all 2,074 Tele Sales** and 730 Internet sales (DQ-04).
- **Promotion and card results show correlation, not cause**; both groups are small (31,006 promoted sales; 223 card-holding buyers).
- **The RFM segments are relative** (quarters of *these* buyers, with recency measured up to the end of 2022), not absolute thresholds.
- **4 years only (2019–2022)**, and no data on marketing spend, returns or competitors.

*Every number comes from a query in [02_mysql_analysis.ipynb](../notebook/02_mysql_analysis.ipynb), saved as CSV in [results/](results/).*
