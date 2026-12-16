# Data-quality log: Day 1

*One row per issue. Reference the ID in code comments, e.g. `# DQ-01: drop the empty customer columns`.*

| ID | Table.column | What is wrong (with numbers) | How I found it (code) | Decision | Impact on results |
|---|---|---|---|---|---|
| DQ-01 | `customers.CUST_SRC_ID`, `customers.CUST_EFF_TO` | Both columns are empty in all 55,500 rows (100% missing) | `customers.isna().all()` | Dropped both columns in pandas with `customers.drop(columns=empty_cols)`. The CSV file is unchanged. | None: they hold no data and no analysis uses them. `customers` goes from 23 to 21 columns. |
| DQ-02 | `sales.QUANTITY_SOLD` | The value is 1 in all 918,843 rows: the column holds no information | `sales["QUANTITY_SOLD"].value_counts()` | Keep the column but don't use it: "units sold" = number of rows (`len()` or `.size()`) | None: summing `QUANTITY_SOLD` would give the same result as counting rows |
| DQ-03 | `sales.PROMO_ID` | `PROMO_ID = 999` means "NO PROMOTION": 887,837 of 918,843 rows (96.6%). Only 31,006 rows (3.4%) had a real promotion. Promo 999 also has placeholder dates (9999-01-01) | `(sales["PROMO_ID"] == 999).mean()` | Treat 999 as "no promotion", not as a promotion. Leave its placeholder dates out of any date calculation | Any promotion analysis covers only 3.4% of sales, so conclusions about promotions rest on a small sample |
| DQ-04 | `customers` vs `sales.CUST_ID` | Only 7,059 of 55,500 customers (12.7%) ever bought something; 48,441 never did | `sales["CUST_ID"].nunique()` vs `len(customers)` | Report "buyers" (7,059) as the customer base; call the 55,500 "registered customers" | Per-customer averages use 7,059 (≈ $13,900 per buyer, not ≈ $1,770) |
| DQ-05 | `channels.CHANNEL_DESC` | The Catalog channel has 0 sales. Tele Sales is tiny: 2,074 rows, $277,426 (0.3% of sales) | `set(channels["CHANNEL_DESC"]) - set(df["CHANNEL_DESC"])` and `df.groupby("CHANNEL_DESC")["AMOUNT_SOLD"].sum()` | Keep Catalog in reports as $0 (with a note) instead of hiding it; don't read much into Tele Sales percentages | Channel charts show 4 channels with sales; growth rates for tiny channels are misleading |

| DQ-06 | `customers.CUST_MARITAL_STATUS`, `customers.CUST_INCOME_LEVEL` | Missing for 17,506 customers (31.5%) and 41 customers (0.1%). These are the only gaps left after DQ-01; `sales`, `channels` and `countries` have none | `customers.isna().sum()` | Filled with `"unknown"` (lowercase, like the other values) via `fillna("unknown")`, after the DQ-01 drop. Text columns only: numbers are never filled with text | No rows lost. "unknown" shows up as its own group in charts (for marital status it's the 2nd-biggest group, so say so when you report it) |

## Control totals after cleaning

| Check | Expected | Mine | OK? |
|---|---|---|---|
| Sales rows | 918,843 | 918,843 (`len(df)`) | ✅ |
| Total `AMOUNT_SOLD` | $98,205,831.21 | $98,205,831.21 (`round(df["AMOUNT_SOLD"].sum(), 2)`) | ✅ |
| Buyers | 7,059 | 7,059 (`sales["CUST_ID"].nunique()`) | ✅ |
