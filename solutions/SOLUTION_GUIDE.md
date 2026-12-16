# Solution guide: the complete solution idea

This guide explains **how the reference solution works and why it is built that way**. The code is in
[`fresher/`](fresher) and [`experienced/`](experienced). Every number is in [`ANSWER_KEY.md`](ANSWER_KEY.md).

## Architecture

```mermaid
flowchart LR
    Q([Question]) --> R{Router}
    R -- "numbers" --> SQL[Question to SQL<br/>sales_enriched view]
    SQL --> DB[(DuckDB<br/>read-only, locked)]
    DB --> T[Table + the SQL used]
    R -- "meaning / documents" --> S[Hybrid search<br/>BM25 + embeddings]
    S --> C[Top 5 chunks]
    C --> L[Local AI model<br/>llama3.2, temperature 0]
    L --> A[Answer + chunk-id citations<br/>or NOT FOUND]
    CSV[(9 Oracle SH CSV files)] --> ETL[01_load_and_checks.py<br/>types, 31 checks, views] --> DB
    DOCS[(SH README + 10-K)] --> IDX[Chunk + index<br/>vectors cached] --> S
```

Fresher version: the same idea, with pandas for data and TF-IDF for search, joined by a keyword router in a notebook.

---

## Day 1: Meet the data

**Idea:** trust nothing until the control totals match.

| | 🌱 Fresher solution (`01_load.ipynb`) | 🚀 Experienced solution (`01_load_and_checks.py`) |
|---|---|---|
| Load | `pd.read_csv` for 5 tables, `parse_dates=["TIME_ID"]` | `read_csv_auto` for all 9 tables into `outputs/sh.duckdb` |
| Type fix | Not needed: pandas reads `AMOUNT_SOLD` as a number | **DQ-01:** `CAST(TRIM(amount_sold) AS DECIMAL(10,2))` |
| Join | 4 merges into one wide `df` | Views: `customers_clean`, `profits` (Oracle's logic) and **`sales_enriched`** |
| Prove it | `assert` on 918,843 rows and $98,205,831.21 | 31 checks: row counts, duplicate keys, orphan keys, DQ-01 to DQ-10. Exits with code 1 if any fail |
| Output | Cleaning log with 7 quirks + decisions | Printed report + a database ready for Days 2-4 |

**Key design decision:** `sales_enriched` is a *semantic layer*: one wide row per sale with readable names, year,
`has_promotion` and `profit` (NULL when the cost is unknown). It makes Day 2 SQL short, and on Day 4 a small local
model writes far better SQL against **one** clear table than against 9 tables with 4-column joins.

## Day 2: Analyse & tell the story

**Idea:** question → metric → group → compare → chart → "so what?".

* **Fresher** (`02_analysis.ipynb`): `groupby`, `pct_change`, `pivot_table` and `pd.cut` for age bands; 4 charts saved
  to `outputs/fresher/`; 5 insights written with the template.
* **Experienced** (`02_sql_analysis.py`): 11 queries saved as CSV files. Year-on-year growth with `LAG`, year-to-date
  running total, best product per year with `QUALIFY RANK()`, margin by category × channel, promotions, RFM with
  `NTILE(4)`, affinity card; plus a 2×3 dashboard (`reports/dashboard.png`).

Pitfalls the solution avoids:
* `NTILE` splits tied values arbitrarily, so results change between runs. **Add a tie-breaker** (`ORDER BY spend, cust_id`).
* DuckDB 2.x: `QUALIFY` cannot be combined with `GROUP BY ALL`. Name the GROUP BY columns.
* DuckDB 2.x: a `fetchone()` result that is not finished blocks the next `con.sql()`. Use `fetchall()`.
* Margins must use only rows that have a cost (`WHERE profit IS NOT NULL`), otherwise they look lower than they are.

Insights: see [`reports/insights_report.md`](reports/insights_report.md).

## Day 3: Ask your documents

**Idea:** retrieval first, generation second. If the right passage is not found, no prompt can fix the answer.

### 🌱 Fresher (`03_doc_qa.ipynb`)
1. Split the README at its headings (18 sections), so each chunk is one meaningful topic.
2. TF-IDF search, top 3 sections → **4 of 5** golden questions found.
3. Diagnose R5: "model" ≠ "models". Fix: **remove stop words, then strip a final "s"** → **5 of 5**.
   (The order matters: stemming first turns "does" into "doe", which slips past the stop-word list and hurts R2.)
4. `answer()` sends only the found sections to `llama3.2` with "use ONLY the sources, cite [S1], else say not found".
   Without Ollama it shows the sources (search-only mode).
5. Comments: keyword rules → themes → crosstab against the affinity card → 3 explained failures.

### 🚀 Experienced (`rag.py`, `eval_rag.py`, `classify_comments.py`)
1. **Parsing the 10-K:** remove the `ix:header` element (hidden XBRL data) and collapse whitespace: about 419,000 characters.
2. **Chunking:** 1,200 characters with 200 overlap (441 chunks with the README). Overlap guarantees that a short fact is
   never cut in half.
3. **Hybrid search:** BM25 is great for exact numbers and names ("67,357", "SQLcl"); embeddings are great for paraphrases.
   Merge both rankings with **reciprocal rank fusion** (score = Σ 1/(60 + rank)), with no score calibration needed.
   `nomic-embed-text` needs the `search_document:` / `search_query:` prefixes.
4. **Caching:** vectors are saved per chunk size (`outputs/doc_vectors_<size>_<overlap>.npy`), so each size is embedded only once.
5. **Grounded prompt:** system rules, chunk ids as citation tags, `temperature 0`, `num_ctx 4096`, and the exact
   refusal string `NOT FOUND`, which is easy to grade.
6. **Evaluation:** hit@5 for 3 search methods × 3 chunk sizes, then correctness, citations and refusal per question.
   Measured BM25 baseline: 0.8 / **0.9** / 0.9. The revenue question K1 is the hard case: tables full of numbers
   make keyword search weak, which is exactly what hybrid search should improve.
7. **Comment labels:** label the **44 unique** texts (not 4,295 rows) with a JSON schema (`format=`), so the model must
   pick from fixed labels; join back; measure accuracy against 12 hand labels. Fallback: keyword rules
   (sentiment 83% on the hand labels).

## Day 4: One assistant

**Idea:** route, answer with evidence, refuse when unsure, and **never trust AI-written SQL**.

* **Fresher** (`04_assistant.ipynb`): `ask()` checks document words first (table, schema, view, install …), then data
  words (year, channel, region, country, category, product, total), and otherwise falls back to documents.
  9 of 10 tests pass in search-only mode. The CEO question needs the AI step to refuse.
* **Experienced** (`assistant.py`, `app.py`, `eval_assistant.py`):
  * Router: the AI model returns JSON with a fixed choice of `data` or `docs`; keyword rules are the fallback.
  * Question → SQL prompt = the `sales_enriched` columns + business hints + **3 example question → SQL pairs**.
  * **Guardrails:** the database is read-only, `enable_external_access=False` (no file reading/writing), `lock_configuration=True`
    (the AI's SQL cannot switch the settings back), only a single `SELECT`/`WITH` statement is accepted, results are capped
    at 200 rows, and a fresh cursor is used per query (thread-safe for Streamlit).
  * Streamlit shows which path answered, the SQL (expandable) or the sources, and the response time.
  * `eval_assistant.py` grades 15 questions on route, answer and seconds. Typical failure types to discuss: wrong
    route, SQL that runs but answers a different question, and a refusal that should have been an answer.

## Running the reference solution

```bash
python solutions/experienced/01_load_and_checks.py   # 31/31 checks, builds outputs/sh.duckdb
python solutions/experienced/02_sql_analysis.py      # CSV files + dashboard
python solutions/experienced/eval_rag.py             # retrieval grid (+ answers if Ollama runs)
python solutions/experienced/classify_comments.py
python solutions/experienced/eval_assistant.py       # needs Ollama
streamlit run solutions/experienced/app.py
```

Fresher solutions: open `solutions/fresher/01_load.ipynb` … `04_assistant.ipynb` and choose **Run All**.

## How the solution was verified

* All notebooks and scripts were run end to end on pandas 3.0, DuckDB 2.0 and Streamlit 1.68, with and without Ollama
  (the AI calls were checked with a stand-in that has the same call shapes, so run the AI steps once on a class laptop).
* The Streamlit app was tested with Streamlit's `AppTest`: data path, document path, error path and example picker.
* Every number in `ANSWER_KEY.md` comes from those runs.

## Extension ideas

* Re-rank the top 20 chunks with a cross-encoder; add metadata filters (README vs 10-K).
* Ask the model for an answer **and** a confidence score; refuse below a threshold.
* Load the same data into Oracle Autonomous AI Database (Always Free) and compare with **Select AI** (questions → SQL) and
  **AI Vector Search** (search documents by meaning) running inside the database.
* Add the FY2025 10-K and answer "how did X change?" questions across two documents.
