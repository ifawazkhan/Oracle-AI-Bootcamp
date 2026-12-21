"""Experienced Day 1 (MySQL) - load Oracle's SH CSV files into a MySQL database.

    .venv/bin/python experienced/mysql/load_sh_to_mysql.py

Reads MySQL settings from the project's .env (copy .env.example). Creates the database
MYSQL_DATABASE (default oracle_sh) and loads the 9 tables. Safe to re-run: every table is
dropped and rebuilt, so the database always matches the CSV files.

On purpose, sales.amount_sold is loaded as TEXT with its trailing spaces (quirk DQ-01), so you
can see the bug in MySQL Workbench. build_and_check.py runs this loader, then fixes DQ-01,
creates the views and checks everything: use that one for a full rebuild.
"""
import os
import re
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import BigInteger, Date, Numeric, String, create_engine, text
from sqlalchemy.engine import URL

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA = ROOT / "data" / "oracle_sh"
load_dotenv(ROOT / ".env")

DATABASE = os.getenv("MYSQL_DATABASE", "oracle_sh")
if not re.fullmatch(r"[A-Za-z0-9_]+", DATABASE):
    raise SystemExit(f"MYSQL_DATABASE must be letters, digits or _ only, got {DATABASE!r}")
if not os.getenv("MYSQL_PASSWORD"):
    raise SystemExit("Set MYSQL_PASSWORD in .env first (copy .env.example to .env).")


def url(database=None):
    return URL.create("mysql+pymysql", username=os.getenv("MYSQL_USER", "root"),
                      password=os.getenv("MYSQL_PASSWORD"), host=os.getenv("MYSQL_HOST", "127.0.0.1"),
                      port=int(os.getenv("MYSQL_PORT", "3306")), database=database,
                      query={"charset": "utf8mb4"})


# Primary keys of the lookup tables (all verified unique) and the 4-column key costs joins on.
PRIMARY_KEYS = {"customers": "cust_id", "products": "prod_id", "channels": "channel_id",
                "countries": "country_id", "promotions": "promo_id", "times": "time_id",
                "supplementary_demographics": "cust_id"}
INDEXES = {"sales": ["cust_id", "prod_id", "time_id", "channel_id", "promo_id"],
           "costs": ["prod_id, time_id, promo_id, channel_id"]}
TABLES = ["sales", "costs", "customers", "products", "channels", "countries",
          "promotions", "times", "supplementary_demographics"]
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
MONEY = re.compile(r"-?\d+(\.\d{1,2})?")


def column_types(raw: pd.DataFrame, typed: pd.DataFrame) -> dict:
    """Pick a MySQL type per column from the raw text values."""
    types = {}
    for col in raw.columns:
        values = raw[col][raw[col] != ""]
        if len(values) and values.str.fullmatch(DATE).all():
            types[col] = Date()                       # 'YYYY-MM-DD' text, incl. 9999-01-01 placeholders
        elif pd.api.types.is_integer_dtype(typed[col]):
            types[col] = BigInteger()
        elif pd.api.types.is_float_dtype(typed[col]) and values.str.fullmatch(MONEY).all():
            types[col] = Numeric(12, 2)               # money-like: at most 2 decimals, stored exactly
        else:
            types[col] = String(255)                  # longest text in the files is 212 characters
    return types


def main():
    server = create_engine(url())
    with server.begin() as con:
        con.execute(text(f"CREATE DATABASE IF NOT EXISTS `{DATABASE}` "
                         "CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci"))
    engine = create_engine(url(DATABASE))

    for table in TABLES:
        start = time.time()
        path = DATA / f"{table}.csv"
        raw = pd.read_csv(path, dtype=str, keep_default_na=False)     # exact text, spaces kept
        typed = pd.read_csv(path, low_memory=False)
        types = column_types(raw, typed)
        df = typed.copy()
        for col, kind in types.items():
            if isinstance(kind, Date):
                df[col] = raw[col].replace("", None)                  # let MySQL parse the dates
        if table == "sales":
            df["AMOUNT_SOLD"] = raw["AMOUNT_SOLD"]                    # DQ-01: keep the trailing spaces
            types["AMOUNT_SOLD"] = String(64)
        df.columns = [c.lower() for c in df.columns]
        types = {c.lower(): t for c, t in types.items()}

        df.to_sql(table, engine, if_exists="replace", index=False, dtype=types,
                  chunksize=5000, method="multi")
        with engine.begin() as con:
            if table in PRIMARY_KEYS:
                con.execute(text(f"ALTER TABLE `{table}` ADD PRIMARY KEY ({PRIMARY_KEYS[table]})"))
            for n, cols in enumerate(INDEXES.get(table, []), 1):
                con.execute(text(f"CREATE INDEX ix_{table}_{n} ON `{table}` ({cols})"))
            rows = con.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
        print(f"{table:<28} {rows:>9,} rows  ({time.time() - start:.1f}s)")

    print(f"\nReady: database `{DATABASE}` on {os.getenv('MYSQL_HOST', '127.0.0.1')}. "
          "Open it in MySQL Workbench.")


if __name__ == "__main__":
    main()
