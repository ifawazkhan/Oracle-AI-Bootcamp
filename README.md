# Ask Oracle SH: sales analysis + document Q&A assistant

A 4-day bootcamp project (🌱 Fresher track). I analysed four years of sales from Oracle's **Sales History (SH)** sample data,
then built an assistant that answers questions from the **data** *and* from **Oracle's documentation**, always showing its
evidence and saying "not found" instead of guessing.

![How the assistant works](outputs/fresher/day4/charts/router_flow.png)

## What it does
`ask(question)` reads the question, looks for clue words and sends it to the right place:

| Question type | Example | Goes to | Answer |
|---|---|---|---|
| Numbers | "Which country had the highest total sales?" | pandas on 918,843 sales | a table in $ M |
| Meaning / definitions | "Which tables are partitioned?" | search the SH README + local AI (llama3.2) | text with a `[S1]` citation |
| Not in the documents | "Who is the CEO of the sample company?" | search + local AI | "I could not find this in the documents." |

**Test result: 10 of 10** mixed questions took the right path and got the right answer
([assistant_test_results.csv](outputs/fresher/day4/reports/assistant_test_results.csv)).

## 3 key insights (2019-2022, $98.2 M in total sales)
1. **Record year after a dip.** Sales fell 7.7% in 2020, then grew to a record **$28.14 M in 2022 (+18.4%)**, 16.9% above 2019.
   Soccer (+46.3%) and Golf (+31.1%) drove the 2022 growth.
2. **One country is more than half the business.** The USA brings in **$52.91 M (53.9%)**, almost 6× Germany ($9.21 M), the next country.
   The company is very exposed to one market.
3. **A few products earn most of the money.** The top 10 of 72 products bring in **67%** of sales; one product,
   the Lithium Electric Golf Caddy, earns **$15.01 M (15.3%)** on its own.

More insights: [insights.md](outputs/fresher/day2/reports/insights.md).

## Limitation
The router uses **keyword rules**, so it only understands the words it was taught. *"How much did we sell in Germany?"*
contains no clue word, so it goes to the documents and returns "not found", although the answer is in the data.
The document search (TF-IDF) also matches exact words only: "model" does not find "models".
Next step: let an AI choose the path and write the query, and use meaning-based search (embeddings).

## How to run it
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-fresher.txt
# install Ollama from https://ollama.com/download, then:
ollama pull llama3.2
.venv/bin/python check_setup.py        # should end with "Ready for Day 1!"
```
Open the notebooks in VS Code (kernel: `.venv`) and run them in order. In `04_assistant.ipynb`, run all cells, then try:
```python
print(ask("Which channel had the highest total sales?"))
print(ask("Which view does the SH schema include?"))
```

## Project map
| Day | Notebook | Outputs |
|---|---|---|
| 1 · Meet the data | [fresher/01_load.ipynb](fresher/01_load.ipynb) | [cleaning log](outputs/fresher/day1/reports/cleaning_log.md): 6 data quirks + decisions |
| 2 · Analyse | [fresher/02_analysis.ipynb](fresher/02_analysis.ipynb) | [insights](outputs/fresher/day2/reports/insights.md), [charts](outputs/fresher/day2/charts) |
| 3 · Ask your documents | [fresher/03_doc_qa.ipynb](fresher/03_doc_qa.ipynb) | [Q&A report](outputs/fresher/day3/reports/doc_qa_report.md): 5 of 6 golden questions |
| 4 · One assistant + demo | [notebook](outputs/experienced/day4/notebook/04_insightdock_assistant.ipynb): my app **InsightDock** extended with an Oracle mode (data + documents), [add-on files](outputs/experienced/day4/insightdock_addon) | [evaluation](outputs/experienced/day4/reports/assistant_eval_report.md): 15 questions × 3 runs, final 13/15 (2 network errors), [demo script](outputs/experienced/day4/reports/demo_script.md) |
| 4 · One assistant | [fresher/04_assistant.ipynb](fresher/04_assistant.ipynb) | [test results](outputs/fresher/day4/reports/assistant_test_results.csv), [demo script](outputs/fresher/day4/reports/demo_script.md) |

### 🚀 Experienced track (MySQL + InsightDock)
| Day | Work | Outputs |
|---|---|---|
| 1 · Load & check in MySQL | [notebook](outputs/experienced/day1/notebook/01_mysql_load_and_checks.ipynb) · one-command rebuild [build_and_check.py](experienced/mysql/build_and_check.py) | [data-quality report](outputs/experienced/day1/reports/data_quality_report.md): 10 quirks, 32/32 checks OK |
| 2 · Analyse with SQL | [notebook](outputs/experienced/day2/notebook/02_mysql_analysis.ipynb): 11 SQL analyses (LAG, running total, RANK, NTILE/RFM) | [management memo](outputs/experienced/day2/reports/management_memo.md), [dashboard](outputs/experienced/day2/charts/dashboard.png), [results CSVs](outputs/experienced/day2/reports/results) |
| 3 · Ask your documents | [notebook](outputs/experienced/day3/notebook/03_hybrid_rag.ipynb): BM25 + embeddings hybrid search (RRF) on the SH README + Oracle 10-K, grounded answers with chunk citations, AI comment labels | [evaluation report](outputs/experienced/day3/reports/eval_report.md): 3 methods × 3 chunk sizes, 9/11 golden answers correct |

**Day 4 assistant (InsightDock, Oracle mode)**

![InsightDock Oracle mode](outputs/experienced/day4/charts/architecture.png)

Run it: start MySQL and Ollama, then `~/project_batch_5/run_oracle_sh.sh` and open http://127.0.0.1:8502.
Evaluate it: `./experienced/insightdock/run_eval.sh` (asks the 15 test questions through the app's own code).

MySQL setup: copy `.env.example` to `.env`, add your MySQL password, then run
`.venv/bin/python experienced/mysql/build_and_check.py`.

The original bootcamp kit README is in [KIT_README.md](KIT_README.md); the full course plan is
[Oracle_AI_Data_Docs_Bootcamp.html](Oracle_AI_Data_Docs_Bootcamp.html).

## Data and licences
Oracle Database Sample Schemas, Sales History (SH): © 2023 Oracle, MIT licence. The SH company is **fictional**:
its figures are not Oracle Corporation's results. Tools: pandas, scikit-learn, matplotlib, Ollama + Llama 3.2.
