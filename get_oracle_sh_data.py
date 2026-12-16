"""Restore Oracle's Sales History (SH) sample data and the Oracle documents used in the bootcamp.

The kit already ships with these files - run this only if they are missing or damaged:

    python get_oracle_sh_data.py          # 9 CSV files + Oracle's SH README
    python get_oracle_sh_data.py --10k    # also Oracle's FY2026 Form 10-K (needs SEC_USER_AGENT)

Data source: https://github.com/oracle-samples/db-sample-schemas (MIT licence).
"""
import csv, io, os, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "https://raw.githubusercontent.com/oracle-samples/db-sample-schemas/main/sales_history/"
TENK_URL = "https://www.sec.gov/Archives/edgar/data/1341439/000119312526277521/orcl-20260531.htm"
DATA, DOCS = HERE / "data" / "oracle_sh", HERE / "docs"
for folder in (DATA, DOCS, HERE / "outputs"):
    folder.mkdir(parents=True, exist_ok=True)


def download(name, target):
    if not target.exists():
        print("downloading", name)
        urllib.request.urlretrieve(BASE + name, target)


for name in ["sales", "customers", "times", "promotions", "costs", "supplementary_demographics"]:
    download(f"{name}.csv", DATA / f"{name}.csv")
download("README.md", DOCS / "sh_README.md")

# products, channels and countries are only shipped as SQL INSERT statements -> convert to CSV
COLUMNS = {
    "channels": "channel_id channel_desc channel_class channel_class_id channel_total channel_total_id",
    "countries": "country_id country_iso_code country_name country_subregion country_subregion_id "
                 "country_region country_region_id country_total country_total_id",
    "products": "prod_id prod_name prod_desc prod_subcategory prod_subcategory_id prod_subcategory_desc "
                "prod_category prod_category_id prod_category_desc prod_weight_class prod_unit_of_measure "
                "prod_pack_size supplier_id prod_status prod_list_price prod_min_price prod_total "
                "prod_total_id prod_src_id prod_eff_from prod_eff_to prod_valid",
}
if not all((DATA / f"{t}.csv").exists() for t in COLUMNS):
    sql = urllib.request.urlopen(BASE + "sh_populate.sql").read().decode("utf-8")
    for table, cols in COLUMNS.items():
        rows = []
        for values in re.findall(rf"INSERT INTO {table} VALUES\s*\((.*?)\);", sql, re.S | re.I):
            values = re.sub(r"to_date\('(\d{4}-\d{2}-\d{2})[^']*',\s*'[^']*'\)", r"'\1'", values)
            line = " ".join(values.split())
            rows.append(next(csv.reader(io.StringIO(line), quotechar="'", skipinitialspace=True)))
        with open(DATA / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(c.upper() for c in cols.split())
            writer.writerows([v.strip() for v in row] for row in rows)
        print(f"{table}.csv: {len(rows)} rows")

if "--10k" in sys.argv:
    target = DOCS / "oracle_10k_fy2026.htm"
    if not target.exists():
        agent = os.environ.get("SEC_USER_AGENT", "")
        if "@" not in agent:
            sys.exit('SEC requires a contact. Set SEC_USER_AGENT="Your Name your.email@example.com" and run again.')
        request = urllib.request.Request(TENK_URL, headers={"User-Agent": agent})
        target.write_bytes(urllib.request.urlopen(request).read())
        print("downloaded", target.name)

print("Ready:", DATA)
