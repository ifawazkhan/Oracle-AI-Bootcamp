# AI Data Analysis + Document Q&A Bootcamp: Oracle Sample Data Kit

> **4-day bootcamp kit** · Python on your laptop · pandas · DuckDB · local AI with Ollama · Streamlit
>
> Two tracks in one classroom: 🌱 **Fresher** (notebooks) and 🚀 **Experienced** (scripts + app).
> Everything runs offline after setup. No cloud account is needed.

Learners analyse four years of sales from Oracle's official **Sales History (SH)** sample database, then build an
assistant that answers questions from the **data** *and* from **Oracle documents**, always showing its evidence.

The full day-by-day plan (schedule, concepts, rubric) is in [`Oracle_AI_Data_Docs_Bootcamp.html`](Oracle_AI_Data_Docs_Bootcamp.html).
Download it and open it in any browser: it works offline, has a Fresher / Experienced switch and prints as a PDF.

---

## Where are the data and the documents?

| What | Where | Details |
|---|---|---|
| **Sales data** (9 tables) | [`data/oracle_sh/`](data/oracle_sh) | Oracle Database Sample Schemas, Sales History (SH), MIT licence. 918,843 sales from 2019 to 2022, 55,500 customers, 72 sports products, 35 countries. A fictional company. |
| **Document 1** | [`docs/sh_README.md`](docs/sh_README.md) | Oracle's own description of the SH schema: tables, columns and relationships (MIT licence). |
| **Document 2** | [`docs/oracle_10k_fy2026.htm`](docs/oracle_10k_fy2026.htm) | Oracle Corporation's Form 10-K annual report for fiscal 2026 (public SEC filing, 22 Jun 2026). |
| **Text data** | `COMMENTS` column in `supplementary_demographics.csv` | 4,295 customer comments (44 unique texts). |
| **Test questions** | [`eval/`](eval) | Golden document questions, 15 assistant test questions and 12 hand-labelled comments. |

All files are included. If any go missing, `python get_oracle_sh_data.py --10k` downloads them again from Oracle's GitHub
and SEC EDGAR.

## What's inside

```
Oracle_AI_Bootcamp_Kit/
├── README.md                      ← you are here
├── Oracle_AI_Data_Docs_Bootcamp.html  ← the 4-day bootcamp plan (open in a browser)
├── NOTICE.md                      ← licences and sources
├── get_oracle_sh_data.py          ← re-download the data/documents (already included)
├── check_setup.py                 ← Day 0: checks Python packages, data, documents and Ollama
├── requirements-fresher.txt / requirements-experienced.txt
├── data/oracle_sh/                ← 9 CSV files · READ-ONLY
├── docs/                          ← the two Oracle documents
├── eval/                          ← golden questions + hand labels used for grading
├── course/                        ← brief, data dictionary, report templates, rubric
├── fresher/                       ← 🌱 STARTER notebooks 01-04 (with TODO cells)
├── experienced/                   ← 🚀 STARTER scripts (with TODO lists)
├── solutions/                     ← 🔑 instructor solutions
│   ├── SOLUTION_GUIDE.md          ← the solution idea, day by day, for both tracks
│   ├── ANSWER_KEY.md              ← every number and expected answer
│   ├── fresher/                   ← completed notebooks 01-04
│   ├── experienced/               ← complete pipeline + Streamlit app + evaluations
│   └── reports/                   ← finished data-quality, insights and RAG evaluation reports + dashboard
└── outputs/                       ← everything the code writes (ignored by Git)
```

> **Teaching tip:** give learners the kit **without** the `solutions/` folder, and share it after Day 4.

## Quick start

```bash
# 1. Install (Python 3.11+)
pip install -r requirements-fresher.txt          # 🌱 fresher
pip install -r requirements-experienced.txt      # 🚀 experienced
# office network with SSL inspection?  pip install --use-feature=truststore -r requirements-....txt

# 2. Local AI model (free, offline): install Ollama from https://ollama.com/download, then
ollama pull llama3.2            # 2.0 GB chat model
ollama pull nomic-embed-text    # 274 MB embedding model (experienced)

# 3. Check everything
python check_setup.py
```

**🌱 Fresher:** open `fresher/01_load.ipynb` in VS Code or Jupyter and work through notebooks 01 → 04.

**🚀 Experienced:** run the scripts from the kit folder, in order:

```bash
python experienced/01_load_and_checks.py     # builds outputs/sh.duckdb
python experienced/02_sql_analysis.py
python experienced/rag.py
python experienced/eval_rag.py
python experienced/classify_comments.py
python experienced/assistant.py
streamlit run experienced/app.py
```

The notebooks and scripts find the `data/` folder on their own, so they work from any subfolder.

## The 4 days

| Day | Theme | 🌱 Fresher | 🚀 Experienced | Checkpoint |
|---|---|---|---|---|
| 1 | Meet the data | pandas: load, inspect, merge, missing values | DuckDB: load, fix types, 31 automated checks, views | 918,843 rows · $98,205,831.21 |
| 2 | Analyse & tell the story | groupby, pivot, 4 charts, 5 insights | Window functions, margin, promotions, RFM customer segments, dashboard | 2022 = $28.14 M (+18.4%) |
| 3 | Ask your documents | TF-IDF search + local AI answers with [S1] citations | BM25 + embeddings hybrid search on the 10-K, evaluation, AI labels for comments | Golden questions answered with sources |
| 4 | One assistant + demo | `ask()` with keyword routing | AI router + locked-down question-to-SQL + RAG in Streamlit | Live demo |

## Control totals

| Check | Expected |
|---|---|
| Sales rows | **918,843** |
| Total `AMOUNT_SOLD` 2019-2022 | **$98,205,831.21** |
| Customers / customers who bought something | 55,500 / **7,059** |
| Sales rows without a cost row | **2,804** ($366,554.96) |
| Profit on the 916,039 rows with a cost | **$20.12 M** (20.6% margin) |

More numbers and expected answers: [`solutions/ANSWER_KEY.md`](solutions/ANSWER_KEY.md).

## No Ollama? Everything still runs

* Notebooks and `rag.py` switch to **search-only mode**: they show the best passages instead of a written answer.
* `classify_comments.py` falls back to keyword rules.
* Only question-to-SQL and `eval_assistant.py` really need the model. They print a clear message telling you to start Ollama.

## Publishing to GitHub

This folder is a ready Git repository. `sales.csv` is 74 MB: GitHub accepts it, with a warning for files over 50 MB.

```bash
git commit -m "Initial bootcamp kit"
gh repo create oracle-ai-bootcamp-kit --private --source . --push
```

## Licences

Oracle sample schema data and README: © 2023 Oracle, MIT licence. The Form 10-K is a public SEC filing.
The SH company is fictional: its figures are **not** Oracle Corporation's results. Details in [`NOTICE.md`](NOTICE.md).
