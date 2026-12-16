# Document Q&A evaluation report: SOLUTION

Produced by `solutions/experienced/eval_rag.py` on the 11 golden questions in `eval/golden_doc_questions.csv`.

## 1. Retrieval: hit@5 (measured)

| Search method | chunk 600 | chunk 1,200 | chunk 2,000 |
|---|---|---|---|
| BM25 (keywords) | 0.8 | **0.9** | 0.9 |
| Embeddings (meaning) | *run with Ollama* | *run with Ollama* | *run with Ollama* |
| Hybrid (RRF) | *run with Ollama* | *run with Ollama* | *run with Ollama* |

Rank of the first chunk that contains the evidence (BM25):

| ID | 600 | 1,200 | 2,000 |
|---|---:|---:|---:|
| R1 partitioned tables | 5 | 3 | 1 |
| R2 view | 7 | 5 | 2 |
| R3 materialized views | 1 | 2 | 1 |
| R4 version + tool | 1 | 1 | 1 |
| R5 what SH models | 1 | 1 | 1 |
| K1 total revenues | 14 | 9 | 10 |
| K2 employees | 1 | 1 | 2 |
| K3 remaining performance obligations | 1 | 2 | 1 |
| K4 cloud share | 1 | 1 | 1 |
| K5 offices | 1 | 2 | 2 |

**Reading:** small chunks (600) split README tables into fragments, which hurts R1 and R2. K1 is hard for keywords
at every size: "total revenues" appears in dozens of 10-K tables and paragraphs, and the exact number is in a table
row with little surrounding text. This is the case hybrid search is expected to fix. Run `eval_rag.py` with
Ollama running to fill in the embedding and hybrid rows and the answer table.

## 2. Answers

Run `python solutions/experienced/eval_rag.py` with Ollama running. It writes `outputs/rag_answers.csv` with
retrieved / correct / cited / seconds for each question, including the refusal X1.

## 3. Comment labels (keyword-rule fallback, measured)

| Metric (12 hand labels) | Result |
|---|---|
| Sentiment accuracy | 83% |
| Theme accuracy | 100% (optimistic: the rules were written after reading the 44 comments) |

Disagreements: "Thanks but even with your discounts, your products are too expensive. Sorry." and "I am unhappy with
the service at your store…" were both labelled *neutral*: a positive word cancels a negative one, or the negative
word is missing from the rule list. That shows why meaning-aware AI labels are worth testing.

## 4. Conclusions

* Use **chunk 1,200 with overlap 200** as the default: best keyword hit rate and still small enough for a 4,096-token context.
* Keep **BM25 inside the hybrid**: exact numbers and names ("SQLcl", "638 billion") are found best by keywords.
* Main failure types to watch: (1) numbers inside large tables (K1), (2) chunk boundaries that cut tables (R1/R2 at
  600), (3) the model answering from general knowledge instead of refusing (X1).
