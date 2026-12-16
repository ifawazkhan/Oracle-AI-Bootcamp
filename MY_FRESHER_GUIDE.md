# My Fresher guide: Day 1 → Day 4

Open this folder in VS Code. In each notebook, click **Select Kernel → Python Environments → .venv**.
Work through the cells from top to bottom. Cells marked **TODO** are yours to complete.
Only open `solutions/fresher/` to compare after you have tried, or when you are stuck for more than 20 minutes.

Background reading before Day 1 (15 min): `course/01_Project_Brief.md`, then `course/02_Data_Dictionary.md`.

---

## Day 1 · Meet the data → `fresher/01_load.ipynb`
Goal: load the tables, understand them, and prove the numbers are right.

- [ ] Run the first cells: load `sales`, `products`, `channels`, `customers`, `countries`; read `sales.info()`.
- [ ] **TODO 1**: print `.shape` of the other 4 tables. Which one is the *fact* table? (sales). The rest are *dimensions*.
- [ ] **TODO 2**: find the 2 completely empty customer columns with `customers.isna().all()`.
- [ ] Run the merge cell that builds one wide table, `df`.
- [ ] **TODO 3**: control totals. `len(df)` must be **918,843** and `df["AMOUNT_SOLD"].sum()` must be **98,205,831.21**.
- [ ] **TODO 4**: hunt for quirks: values of `QUANTITY_SOLD`, share of `PROMO_ID == 999`,
      number of buyers (`sales["CUST_ID"].nunique()` → 7,059), and the channel with no sales.
- [ ] **TODO 5**: write `cleaning_log.md` (template: `course/03_Data_Quality_Log_TEMPLATE.md`) with 5 quirks + your decision for each.

✅ End of day: the notebook runs top to bottom · both totals match · 5 quirks logged.

## Day 2 · Analyse & tell the story → `fresher/02_analysis.ipynb`
Goal: answer 8 business questions, make 4 charts, write 5 insights.

- [ ] Q1 (worked example): sales by year. 2022 = **$28.14 M (+18.4%)**.
- [ ] Q2: sales by channel + % share + chart. Direct Sales ≈ $57.88 M (58.9%).
- [ ] Q3: sales by category + chart (Baseball first, $31.16 M). Bonus: a category × year pivot table.
- [ ] Q4 + Q5: sales by region and the top 5 countries + chart (USA $52.91 M).
- [ ] Q6: top 10 products with their share (Lithium Electric Golf Caddy $15.01 M).
- [ ] Q7: age bands (given) + sales and buyers by gender.
- [ ] Q8: share of sales with no promotion → **96.6%**.
- [ ] Charts are saved in `outputs/fresher/`. Give every chart a title and units.
- [ ] Write `insights.md` (template: `course/04_Insights_Report_TEMPLATE.md`):
      5 insights, each saying *what happened · by how much · why it matters · what to do next*.

✅ End of day: 8 questions answered · 4 charts · 5 insights.

## Day 3 · Ask your documents → `fresher/03_doc_qa.ipynb`
Goal: an assistant that answers only from Oracle's SH README, cites `[S1]`, and says "not found" when it should.
Needs Ollama running with `llama3.2` (without it, the notebook shows only the best passages).

- [ ] Run the cells: split the README at each heading → TF-IDF search → `answer()` with the local AI.
- [ ] Try 5 of your own questions. Does the right section come first?
- [ ] **TODO 1**: run the golden questions from `eval/golden_doc_questions.csv` (R1–R5 + X1).
      For each, record: right section found? correct? cited? X1 must be **refused**.
      One question fails: find out why (clue: "model" ≠ "models").
- [ ] Run the comment tagger (keyword rules), and compare themes for affinity-card holders vs others.
- [ ] **TODO 2**: find 3 comments the rules got wrong and explain why.
- [ ] Stretch: try the 10-K (`docs/oracle_10k_fy2026.htm`) and see how much harder search becomes.

✅ End of day: ≥ 4 of 5 README questions find the right section · answers cite [S1] · X1 refused · 3 failed tags explained.

## Day 4 · One assistant + demo → `fresher/04_assistant.ipynb`
Goal: one `ask(question)` that sends number questions to pandas and "what does it mean" questions to the documents.

- [ ] Run the router starter: keyword rules → pandas answers (Day 2) or `answer()` (Day 3).
- [ ] **TODO 2**: test 10 questions (5 data, 4 documents, 1 unanswerable) and build a results table:
      right path? right answer? Ideas in `eval/assistant_test_questions.csv`.
- [ ] Improve the keyword rules until at least **8 of 10** are correct.
- [ ] **TODO 3**: what failed and why? What would you change with one more day?
- [ ] Write a project `README.md`: what it does, how to run it, 3 key insights, 1 limitation.
- [ ] Rehearse a **5-minute demo** (`course/06_Demo_and_Rubric.md`): business question → 3 insights with charts
      → 2 data + 2 document questions live → the question it must refuse → one failure and what you learned.

✅ Capstone: ≥ 8/10 correct · README with insights + a limitation · demo delivered.
