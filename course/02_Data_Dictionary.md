# Data dictionary: Oracle Sales History (SH)

Oracle's full description (every column, key and relationship) is in [`../docs/sh_README.md`](../docs/sh_README.md).
This page lists what the bootcamp uses.

## How the tables join

```mermaid
erDiagram
    SALES }o--|| PRODUCTS : prod_id
    SALES }o--|| CUSTOMERS : cust_id
    SALES }o--|| CHANNELS : channel_id
    SALES }o--|| PROMOTIONS : promo_id
    SALES }o--|| TIMES : time_id
    CUSTOMERS }o--|| COUNTRIES : country_id
    COSTS }o--|| PRODUCTS : prod_id
    SUPPLEMENTARY_DEMOGRAPHICS |o--|| CUSTOMERS : cust_id
```

`COSTS` joins to `SALES` on **four** columns: `prod_id, time_id, promo_id, channel_id`.

## Tables and the columns you will use

| File | Rows | Key columns |
|---|---:|---|
| `sales.csv` (fact) | 918,843 | `PROD_ID`, `CUST_ID`, `TIME_ID` (date), `CHANNEL_ID`, `PROMO_ID`, `QUANTITY_SOLD`, `AMOUNT_SOLD` (US$) |
| `costs.csv` (fact) | 82,112 | `PROD_ID`, `TIME_ID`, `PROMO_ID`, `CHANNEL_ID`, `UNIT_COST`, `UNIT_PRICE` |
| `products.csv` | 72 | `PROD_ID`, `PROD_NAME`, `PROD_SUBCATEGORY`, `PROD_CATEGORY`, `PROD_LIST_PRICE` |
| `channels.csv` | 5 | `CHANNEL_ID`, `CHANNEL_DESC` (Direct Sales, Tele Sales, Catalog, Internet, Partners), `CHANNEL_CLASS` |
| `promotions.csv` | 503 | `PROMO_ID`, `PROMO_NAME`, `PROMO_CATEGORY`, `PROMO_COST`, `PROMO_BEGIN_DATE`, `PROMO_END_DATE` |
| `customers.csv` | 55,500 | `CUST_ID`, `CUST_GENDER`, `CUST_YEAR_OF_BIRTH`, `CUST_MARITAL_STATUS`, `CUST_INCOME_LEVEL`, `CUST_CREDIT_LIMIT`, `COUNTRY_ID` |
| `countries.csv` | 35 | `COUNTRY_ID`, `COUNTRY_NAME`, `COUNTRY_SUBREGION`, `COUNTRY_REGION` |
| `times.csv` | 1,826 | `TIME_ID` + calendar and fiscal weeks, months, quarters and years |
| `supplementary_demographics.csv` | 4,500 | `CUST_ID`, `EDUCATION`, `OCCUPATION`, `HOUSEHOLD_SIZE`, `AFFINITY_CARD` (0/1), `COMMENTS` (free text) |

## Data quirks (all verified)

| ID | Quirk | Impact / decision |
|---|---|---|
| DQ-01 | Every `sales.csv` line ends with trailing spaces | DuckDB reads `AMOUNT_SOLD` as text. Fix with `CAST(TRIM(...) AS DECIMAL(10,2))`. pandas copes. |
| DQ-02 | `QUANTITY_SOLD` is always 1 | Units sold = number of rows. |
| DQ-03 | `PROMO_ID` 999 = "NO PROMOTION", with placeholder dates of 9999-01-01 | 96.6% of sales. Never use those dates in calculations. |
| DQ-04 | 2,804 sales rows ($366,554.96) have no cost row | Profit only for 916,039 rows, the same as Oracle's `PROFITS` view. |
| DQ-05 | `CUST_MARITAL_STATUS` missing for 17,506; `CUST_INCOME_LEVEL` for 41 | Label as "unknown". |
| DQ-06 | `CUST_SRC_ID` and `CUST_EFF_TO` are always empty | Drop them. |
| DQ-07 | Only 7,059 of 55,500 customers bought something | "Customers" ≠ "buyers". |
| DQ-08 | Catalog channel: 0 sales; Middle East: $903.83 in total | Tiny groups give misleading percentages. |
| DQ-09 | `HOUSEHOLD_SIZE` is text: 1, 2, 3, 4-5, 6-8, 9+ | It is a category, not a number. |
| DQ-10 | 4,295 comments, only 44 unique | Label the 44 unique texts once and join the labels back. |
