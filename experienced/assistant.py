"""Day 4 (experienced) - STARTER: one assistant for the sales data (question -> SQL) and the documents (RAG).

    python experienced/assistant.py        (needs Ollama and outputs/sh.duckdb)

TODO (see the bootcamp plan, Day 4):
  1. Point the SQL prompt at your sales_enriched view (one wide table is far easier for a small model).
  2. Add 3-5 example question -> SQL pairs to the prompt (few-shot) and measure the difference.
  3. Grade the assistant on the 15 questions in eval/assistant_test_questions.csv: route, answer, seconds.
"""
import json
import re
from pathlib import Path

import duckdb
import ollama

from rag import answer

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())

# Read-only, no file access, settings locked: AI-written SQL can only read these tables
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True,
                     config={"enable_external_access": False, "lock_configuration": True})
TABLES = ["sales", "profits", "products", "channels", "customers", "countries", "promotions", "times"]
SCHEMA = "\n".join(
    f"{t}(" + ", ".join(row[0] for row in con.execute(f"DESCRIBE {t}").fetchall()) + ")" for t in TABLES)
HINTS = ("money = amount_sold; profit is profits.profit; promo_id 999 means no promotion; "
         "customers join countries on country_id; year(time_id) gives the year.")


def llm(prompt, fmt=None):
    reply = ollama.chat(model="llama3.2", format=fmt, options={"temperature": 0, "num_ctx": 4096},
                        messages=[{"role": "user", "content": prompt}])
    return reply.message.content


def route(question):
    fmt = {"type": "object", "required": ["route"],
           "properties": {"route": {"type": "string", "enum": ["data", "docs"]}}}
    prompt = ("Reply 'data' if the question needs numbers from the sales database "
              "(sales, profit, products, customers, channels, countries, years). "
              "Reply 'docs' if it asks about schema definitions or Oracle's annual report.\n"
              f"Question: {question}")
    return json.loads(llm(prompt, fmt))["route"]


def ask_data(question):
    text = llm(f"Write ONE DuckDB SQL SELECT query.\nTables:\n{SCHEMA}\nHints: {HINTS}\n"
               f"Return only the SQL.\nQuestion: {question}")
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", text, re.S | re.I)
    sql = (fenced.group(1) if fenced else text).strip().rstrip(";")
    if ";" in sql or not re.match(r"(?is)(select|with)\b", sql):
        raise ValueError(f"Refused: not a single SELECT query\n{sql}")
    return sql, con.cursor().sql(sql).limit(200).df()


def ask(question):
    if route(question) == "data":
        sql, table = ask_data(question)
        return {"type": "data", "sql": sql, "table": table}
    text, hits = answer(question)
    return {"type": "docs", "answer": text, "sources": [h["id"] for h in hits]}


if __name__ == "__main__":
    for q in ["Which channel had the highest sales in 2022?", "Which SH tables are partitioned?"]:
        print(q, "->", ask(q))
