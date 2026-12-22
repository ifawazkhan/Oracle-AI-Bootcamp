# Day 4 evaluation: InsightDock in Oracle SH mode (data + documents)

**App:** my existing Streamlit app **InsightDock**, extended with an Oracle mode instead of building a new app ([architecture](../charts/architecture.png)).
**Test set:** `eval/assistant_test_questions.csv`: 15 questions = 8 data (D1–D8) + 6 documents (R1, R4, K1, K2, K3, K5) + 1 that must be refused (X1).
**Model:** Azure OpenAI `gpt-5-mini` for routing, SQL and document answers · `nomic-embed-text` (local Ollama) for document search.
**Harness:** [eval_insightdock.py](../../../../experienced/insightdock/eval_insightdock.py) asks every question exactly as the app does. Raw rows: [assistant_eval.csv](assistant_eval.csv) (3 runs × 2 setups), [assistant_eval_final.csv](assistant_eval_final.csv), [docs_top5_vs_top8.csv](docs_top5_vs_top8.csv).

`gpt-5-mini` has no temperature setting, so the same question can produce different SQL. That's why each setup was run **3 times**.

## Results

| setup | runs | route correct | **correct** | data correct | docs correct | median s | max s |
|---|---|---|---|---|---|---|---|
| A · InsightDock as-is (no hints, top 5 chunks) | 3 × 15 | 100% | **76%** (34/45) | 79% (19/24) | 71% (15/21) | 4.9 | 9.3 |
| B · + Oracle SQL hints (top 5) | 3 × 15 | 96%¹ | **80%** (36/45) | 88% (21/24)¹ | 71% (15/21) | 4.6 | 18.3 |
| **C · final: hints + top 8 chunks** | 1 × 15 | 87%¹ | **87%** (13/15) | 75% (6/8)¹ | **100% (7/7)** | 4.7 | 32.2¹ |

¹ All the route misses and the "data" misses in B and C are **Azure connection errors** (`APIConnectionError` / request failed): 3 in B, 2 in C. Leaving those out, **B answered 21/21 data questions correctly and C answered 13/13**.

**Per question (correct out of 3 runs, A → B):**
- D8 (no-promotion %): **0 → 3** 🎯
- D6: 2 → 3
- K1 and K5: 0 → 0 in both. They were fixed by top 8 in setup C.
- Everything else: 3/3 in both, except network errors.

**Response time:** data questions take about 6 s (route + SQL generation + MySQL); document questions take about 4 s (route + search + answer). Document answers in C **cited their chunk id 100% of the time** (Day 3 with llama3.2: 55%).

## Top 3 kinds of failure, and the fix for each

| # | Failure | Example | Fix | Status |
|---|---|---|---|---|
| 1 | **Hidden data conventions:** the SQL is valid but answers the wrong question | D8: the model wrote `promo_id IS NULL` for "no promotion" and got **0.00%**, but in this data "no promotion" is `promo_id = 999` (Day 1 quirk DQ-03) | Domain notes + 3 example question → SQL pairs added to data questions in Oracle mode (`oracle_docs.SQL_HINTS`) | ✅ Fixed: D8 0/3 → 3/3 |
| 2 | **Search misses:** the right chunk isn't among the chunks the model reads, so the answer is NOT FOUND | K1 (revenue $67,357 M) and K5 (Austin): the right 10-K chunk ranked **6th**; top 5 never saw it | Read the **top 8** chunks | ✅ Fixed: docs 5/7 → 7/7, +0.4 s |
| 3 | **SQL that fails to run, plus network errors** | `ONLY_FULL_GROUP_BY` errors (D4); an empty/over-long SQL reply (D6); `YEAR(time_id)` rejected by InsightDock's safety check (sqlglot turns `YEAR(x)` into `YEAR(TS_OR_DS_TO_DATE(x))`, which isn't allowlisted); Azure `APIConnectionError` | Hints steer the model to `times.calendar_year`; **next:** retry once with the MySQL error message, retry transient network errors, and allow `TS_OR_DS_TO_DATE` inside `YEAR()` in the policy | 🟡 Partly: avoided with hints; retry and policy fix proposed |

## Guardrails (what keeps it safe)
- **Read-only:**
  - writes are disabled in Oracle mode (`CHATBOT_ALLOW_MUTATIONS=false`)
  - InsightDock opens a `READ ONLY` MySQL session
  - its sqlglot policy allows only SELECT on the 9 discovered tables, with allowlisted functions
- **Answers show their evidence:** data answers show the SQL that ran; document answers list the chunk ids, or say **NOT FOUND** (X1: 7/7 refusals across all runs).
- **Unchanged app:** Oracle mode is 3 new files. `chat_app.py`, `llm.py`, the SQL policy and `.env` were not modified.

## Limitations
- 15 questions; "correct" is an automatic text/number match, not a human review.
- Results depend on Azure availability: 5 of 105 calls failed with connection errors during testing.
- The final setup was run once, not 3 times (the Azure connection was slow, at about 47 minutes for 90 questions).
- Document search needs Ollama running for the meaning part; without it the add-on falls back to keyword search (BM25).
