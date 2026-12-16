# Project brief: "Ask Oracle SH"

## The business story

You have just joined the analytics team of the **SH company**, the fictional sports-equipment retailer in Oracle's
Sales History sample database. It sells baseball, golf, soccer, tennis and cricket equipment to customers in
35 countries through Direct Sales, Partners, Internet and Tele Sales.

Leadership wants two things by Friday:

1. **A trustworthy review of 2019-2022:** where revenue and profit came from, which customers matter, and whether
   promotions and the affinity card work.
2. **An assistant** that answers questions from the **sales data** and from **documents** (Oracle's description of
   the database, and Oracle's annual report), and that **never makes things up**.

## Golden rule

**No source, no answer.** Every number must come from code you can show. Every document answer must cite the
passage it used, or say "not found".

## Deliverables

| Day | 🌱 Fresher | 🚀 Experienced |
|---|---|---|
| 1 | `fresher/01_load.ipynb` runs; control totals match; `cleaning_log.md` with 5 quirks | `outputs/sh.duckdb` built by one script; all checks OK; data-quality report covering 10 quirks |
| 2 | 8 questions answered; 4 charts; 5 insights | 6+ SQL analyses; dashboard; 1-page memo |
| 3 | Search finds at least 4 of 5 README answers; answers cite [S1]; unknown question refused; comment themes | Hybrid search; evaluation report (3 methods × 3 chunk sizes); comment labels checked against hand labels |
| 4 | `ask()` gets at least 8 of 10 questions right; README; 5-minute demo | Streamlit app; 15-question evaluation with response times; Git repository; 7-minute demo |

## Rules of the road

* `data/` and `docs/` are **read-only**. Every fix happens in code and is written down.
* Check every number against the control totals in the main README before you put it on a slide.
* AI assistants (Copilot, ChatGPT, the local model) may draft code. Log useful prompts in `prompt_log.md`.
* Never paste company or personal data into online AI tools.
* Commit at least twice a day with meaningful messages (`feat:`, `fix:`, `docs:`, `data:`).
