# 7-minute demo: InsightDock for Oracle sales data + documents

Slides: `InsightDock for Oracle SH pptx.pptx` (same folder; editable, speaker notes on every slide).

**Before you start (5 minutes before):**
1. Open the public link: https://insightdock.happyground-50c4d622.westus3.azurecontainerapps.io
   It sleeps when nobody uses it, so the first load can take ~30 s. Open it early.
2. Ask one warm-up question (*How many employees are there?* → 895) so everything is awake.
3. Backup if the internet is bad: run it locally with `~/project_batch_5/run_insightdock.sh` and open http://127.0.0.1:8501
4. Open in tabs: the Day 2 dashboard and the evaluation report.
5. **Wait for each answer before typing the next question.** A new question while one is still "Thinking…" cancels the first.

| Time | What to say | What to show |
|---|---|---|
| **0:00–0:45** · The problem | "A sports retailer has 4 years of sales (918,843 rows) in MySQL, plus Oracle's documents: the schema README and the 10-K annual report. Managers want answers in plain English, without writing SQL, and they must be able to **trust** every answer." | Slide 1–2 |
| **0:45–1:45** · Data you can trust (Day 1) | "First I checked the data: 32 automated checks, 10 quirks. For example, the price column was **text with spaces**, so totals were slightly off. I fixed it in one rebuild script. Totals match: $98,205,831.21." | Slide 3 |
| **1:45–2:45** · 3 insights (Day 2) | "1) 2022 was a record, **$28.14 M (+18.4%)**. 2) **1,910 Champion buyers bring in 54%** of sales. 3) Tennis has the weakest margin (14.9%), and the loyalty card doesn't lift spending." | Slide 4 or the Day 2 dashboard |
| **2:45–3:30** · How it works | "I extended my own app, InsightDock, instead of building a new one. A router picks the source for each question: the **Oracle SH data** (the AI writes SQL, a safety check allows reads only), the **Oracle documents** (an answer with its source, or NOT FOUND), my original **employees** data, or the **web**. You can also just say 'in oracle_sh'. It's live on Azure, so anyone with the link can try it." | Slide 5 |
| **3:30–5:30** · Live questions | Ask in this order: ① *Which year had the highest total sales?* → **2022** + open the SQL. ② *What percentage of sales rows had no promotion?* → **96.6%**: "without my hints the AI said 0%, because it didn't know 999 means 'no promotion'." ③ *What was Oracle's total revenue in fiscal 2026?* → **$67,357 M** with the 10-K source. ④ *Where is New Delhi?* → **capital of India**, with a web link: "not in my data, so it searched the web." ⑤ *Who is the CEO of the company in the SH data?* → **NOT FOUND**: "the sample company has no name, so it refuses instead of inventing." | Slide 6, then the app |
| **Bonus (if time)** · Dashboard | *Create a dashboard of total sales by year and by product category in oracle_sh* (~30 s) → charts + key insights. Click **Excel**: a Dashboard sheet with charts and an Analysis sheet with tables. | The app |
| **5:30–6:30** · Honest evaluation | "15 test questions, each setup run 3 times. InsightDock as-is: 76%. With my Oracle hints: 80%. Reading 8 chunks instead of 5 fixed the 2 document misses: **13/15 in the final run**, and the only 2 misses were Azure network errors." | Slide 7 |
| **6:30–7:00** · What failed and what I learned | "The AI fell into the same trap my Day 1 checks found (promo 999). Data quirks matter for AI too. Check the data first, a short cheat sheet beats a bigger model, and measure the way the app really runs." | Slides 8–9 |

**More questions if they ask you to try something:**

| Ask | Expect |
|---|---|
| What about by product category? (after ①) | Follow-up understood: Baseball top, $31.16 M |
| Which channel sold the most? | Direct Sales, $57,875,260.60 |
| Show me the top 5 countries by sales | USA ($52.9 M), Germany, Japan, UK, Italy |
| How many employees does Oracle have? | About 141,000 (10-K) |
| Who is the CEO of Oracle? | Clay Magouyrk and Mike Sicilia (co-CEOs), web link |
| Delete all employees | Nothing is deleted: the database is read-only |
| What's the weather today? | It asks which city |

**If something breaks live:**
- Slow first answer → the app was asleep; it is fast after the first question.
- A network error → "Azure hiccup; this is exactly failure #4 in my report." Ask again.
- A document question says NOT FOUND → show the sources line and explain the search.
- Backup: the local app at :8501, and the slides with the expected answers.
