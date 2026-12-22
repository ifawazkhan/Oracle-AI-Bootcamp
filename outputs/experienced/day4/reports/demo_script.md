# 7-minute demo: InsightDock for Oracle sales data + documents

**Before you start (2 minutes before):**
1. Open MySQL. If needed, rebuild the database: `.venv/bin/python experienced/mysql/build_and_check.py` (32/32 OK).
2. Open the Ollama app (for document search).
3. Start the app: `~/project_batch_5/run_oracle_sh.sh` and open http://127.0.0.1:8502
4. Open in tabs: the Day 2 dashboard, the architecture diagram, and the evaluation report.
5. Ask one warm-up question so everything is loaded.

| Time | What to say | What to show |
|---|---|---|
| **0:00–0:45** · The problem | "A sports retailer has 4 years of sales (918,843 rows) in MySQL, plus Oracle's documents: the schema README and the 10-K annual report. Managers want answers in plain English, without writing SQL, and they must be able to **trust** every answer." | Title + one line |
| **0:45–1:45** · Data you can trust (Day 1) | "First I checked the data: 32 automated checks, 10 quirks. For example, the price column was **text with spaces**, so totals were slightly off. I fixed it in one rebuild script. Totals match: $98,205,831.21." | `build_and_check_output.txt` (32/32 OK) |
| **1:45–2:45** · 3 insights (Day 2) | "1) 2022 was a record, **$28.14 M (+18.4%)**. 2) **1,910 Champion buyers bring in 54%** of sales. 3) Tennis has the weakest margin (14.9%), and the loyalty card doesn't lift spending." | Day 2 dashboard |
| **2:45–3:30** · How it works | "I extended my own app, InsightDock, instead of building a new one. A router sends each question either to the **data** (the AI writes SQL, a safety check allows SELECT only, MySQL is read-only) or to the **documents** (hybrid search, then an answer with sources, or NOT FOUND)." | `architecture.png` |
| **3:30–5:30** · Live questions | Ask in this order: ① *Which year had the highest total sales?* → 2022 + the SQL. ② *What percentage of sales rows had no promotion?* → **96.6%**: "without my hints the AI said 0%, because it didn't know 999 means 'no promotion'." ③ *What were Oracle's total revenues in fiscal 2026?* → **$67,357 M** with a source chunk. ④ *Who is the CEO of the fictional SH sample company?* → **NOT FOUND**: "it refuses instead of inventing." | The app at :8502 |
| **5:30–6:30** · Honest evaluation | "15 test questions, each setup run 3 times. InsightDock as-is: 76%. With my Oracle hints: 80%, and 100% of the data questions that reached the model. Reading 8 chunks instead of 5 fixed the 2 document misses: **13/15 in the final run**, and the only 2 misses were Azure network errors. About 6 s for data and 4 s for documents." | `assistant_eval_report.md` table |
| **6:30–7:00** · What failed and what I learned | "The AI fell into the same trap my Day 1 checks found (promo 999). Data quirks matter for AI too. Next: retry on SQL errors and network errors, and fix the safety check so it accepts `YEAR()`." | Failure table |

**If something breaks live:**
- No answer or a network error → "Azure is slow; this is exactly failure #3 in my report." Ask again.
- A document question says NOT FOUND → show the sources line and explain the search.
- Backup: screenshots of each live answer, and the evaluation CSV.
