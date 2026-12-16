# Copilot instructions: Oracle AI Data + Docs Bootcamp

This repository is a 4-day training kit: data analysis + document Q&A on Oracle's Sales History (SH) sample data.
Use this context for every suggestion and chat answer.

## Project context
- Data: `data/oracle_sh/*.csv`, the Oracle SH sample schema (fictional sports-equipment company, sales 2019-2022, US$).
- Documents: `docs/sh_README.md` (SH schema description) and `docs/oracle_10k_fy2026.htm` (Oracle's FY2026 Form 10-K).
- Two tracks: `fresher/` notebooks (pandas, TF-IDF) and `experienced/` scripts (DuckDB, BM25 + embeddings, Streamlit).
- `solutions/` holds the instructor solutions. Do not copy from it when helping a learner with a starter file.

## Data rules
- `data/` and `docs/` are read-only. Fix problems in code and reference the issue ID, e.g. `# DQ-04`.
- Control totals: 918,843 sales rows and $98,205,831.21 total `AMOUNT_SOLD`. Suggest a check after every join.
- `PROMO_ID` 999 means "no promotion". `QUANTITY_SOLD` is always 1. Costs join sales on 4 columns:
  `prod_id, time_id, promo_id, channel_id`.
- In DuckDB, `AMOUNT_SOLD` loads as text (trailing spaces): use `CAST(TRIM(amount_sold) AS DECIMAL(10,2))`.

## Code conventions
- Find the kit folder with `next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "data" / "oracle_sh").is_dir())`
  in notebooks, and with `Path(__file__).resolve().parents` in scripts.
- DuckDB 2.x: use `con.execute(sql).fetchall()` or `con.sql(sql).df()`, not `fetchone()` followed by more queries.
  Do not combine `QUALIFY` with `GROUP BY ALL`. Add a tie-breaker column to `NTILE`/`RANK` ordering.
- Local AI: the `ollama` package with `llama3.2` (chat) and `nomic-embed-text` (embeddings), `temperature 0`.
  Code must still run when Ollama is off (search-only / keyword fallback).
- AI-written SQL runs only on a read-only connection with `enable_external_access=False` and
  `lock_configuration=True`, as a single SELECT statement with a row limit.

## Answer style
- Explain *why* the code works in 2-3 lines, and suggest one check that proves the result (row count, control total,
  a golden question).
- For document answers: no source, no answer.
