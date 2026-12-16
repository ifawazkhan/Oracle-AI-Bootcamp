"""Day 4 (experienced) - SOLUTION: one assistant for the sales data and the Oracle documents.

    python solutions/experienced/assistant.py "Which channel had the highest sales in 2022?"

* route()    AI router with a fixed JSON answer ("data" or "docs"); keyword rules when Ollama is off
* ask_data() question -> SQL on the read-only sales_enriched view (few-shot prompt + guardrails)
* ask()      returns a dict the Streamlit app (app.py) and eval_assistant.py can display or grade
Needs outputs/sh.duckdb from 01_load_and_checks.py.
"""
import json
import re
import sys
import time
from pathlib import Path

import duckdb

from rag import CHAT_MODEL, answer, ollama_ok

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DB = ROOT / "outputs" / "sh.duckdb"
if not DB.exists():
    sys.exit("outputs/sh.duckdb not found - run solutions/experienced/01_load_and_checks.py first.")

# Guardrails: read-only, no file access, settings locked -> AI-written SQL can only read the database
con = duckdb.connect(str(DB), read_only=True,
                     config={"enable_external_access": False, "lock_configuration": True})
COLUMNS = ", ".join(f"{name} {dtype}" for name, dtype, *_ in con.execute("DESCRIBE sales_enriched").fetchall())
SQL_PROMPT = f"""You write DuckDB SQL for one table:
sales_enriched({COLUMNS})
One row = one item sold in 2019-2022. Money is amount_sold (US$). profit is NULL when the cost is unknown.
has_promotion is false for sales without a promotion. country_region is Americas, Europe, Asia, Oceania, ...

Examples
Q: Total sales by channel in 2021?
SQL: SELECT channel_desc, ROUND(SUM(amount_sold), 2) AS sales FROM sales_enriched WHERE year = 2021 GROUP BY channel_desc ORDER BY sales DESC
Q: Top 3 products by profit?
SQL: SELECT prod_name, ROUND(SUM(profit), 2) AS profit FROM sales_enriched GROUP BY prod_name ORDER BY profit DESC LIMIT 3
Q: How many customers bought something in Germany?
SQL: SELECT COUNT(DISTINCT cust_id) AS buyers FROM sales_enriched WHERE country_name = 'Germany'

Write ONE SELECT statement for the question. Reply with the SQL only.
Q: {{question}}
SQL:"""

DATA_WORDS = ["sales", "sold", "profit", "margin", "customer", "buyer", "channel", "category", "product",
              "country", "region", "year", "month", "promotion", "how many", "total amount"]
DOC_WORDS = ["oracle", "10-k", "schema", "table", "column", "view", "install", "partition", "employees",
             "fiscal", "ceo", "office", "obligation"]


def llm(prompt, fmt=None):
    import ollama
    reply = ollama.chat(model=CHAT_MODEL, format=fmt, options={"temperature": 0, "num_ctx": 4096},
                        messages=[{"role": "user", "content": prompt}])
    return reply.message.content


def route(question):
    if not ollama_ok():
        q = question.lower()
        return "docs" if any(w in q for w in DOC_WORDS) or not any(w in q for w in DATA_WORDS) else "data"
    fmt = {"type": "object", "required": ["route"],
           "properties": {"route": {"type": "string", "enum": ["data", "docs"]}}}
    prompt = ("Reply 'data' if the question needs numbers from the SH sample company's sales database "
              "(sales, profit, products, customers, channels, countries, years, promotions). "
              "Reply 'docs' if it asks about the SH schema definition (tables, views, installation) "
              "or about Oracle Corporation's annual report (revenue, employees, offices, risks).\n"
              f"Question: {question}")
    return json.loads(llm(prompt, fmt))["route"]


def clean_sql(text):
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    sql = (fenced.group(1) if fenced else text).strip()
    sql = re.sub(r"^\s*SQL:\s*", "", sql, flags=re.I).strip().rstrip(";").strip()
    if ";" in sql or not re.match(r"(?is)(select|with)\b", sql):
        raise ValueError(f"Refused: the model did not return a single SELECT statement:\n{sql}")
    return sql


def ask_data(question):
    if not ollama_ok():
        raise RuntimeError("Data questions need the local AI model - start Ollama (ollama run llama3.2).")
    sql = clean_sql(llm(SQL_PROMPT.format(question=question)))
    table = con.cursor().sql(sql).limit(200).df()
    return sql, table


def ask(question):
    start = time.perf_counter()
    kind = route(question)
    if kind == "data":
        sql, table = ask_data(question)
        result = {"type": "data", "sql": sql, "table": table}
    else:
        text, hits = answer(question)
        result = {"type": "docs", "answer": text, "sources": [h["id"] for h in hits]}
    result["seconds"] = round(time.perf_counter() - start, 2)
    return result


if __name__ == "__main__":
    questions = sys.argv[1:] or ["Which channel had the highest total sales in 2022?", "Which SH tables are partitioned?"]
    for q in questions:
        r = ask(q)
        print(f"\nQ: {q}  ->  {r['type']} ({r['seconds']} s)")
        print(f"{r['sql']}\n{r['table'].to_string(index=False)}" if r["type"] == "data"
              else f"{r['answer']}\nSources: {r['sources']}")
