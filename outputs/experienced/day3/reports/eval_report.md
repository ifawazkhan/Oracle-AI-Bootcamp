# Evaluation report: document Q&A (hybrid RAG) + AI comment labels

**Documents:** Oracle SH README (21,035 characters) + Oracle Form 10-K FY2026 (418,937 characters, hidden XBRL data removed)
**Models (local, Ollama):** `nomic-embed-text` for meaning search · `llama3.2` (temperature 0) for answers and labels
**Answer key:** `eval/golden_doc_questions.csv`: 10 answerable questions (R1–R5 README, K1–K5 10-K) + 1 that must be refused (X1)
**Notebook:** [03_hybrid_rag.ipynb](../notebook/03_hybrid_rag.ipynb) · raw results: [retrieval_grid.csv](retrieval_grid.csv), [golden_answers.csv](golden_answers.csv), [comment_labels.csv](comment_labels.csv)

## How it works
1. **Chunk:** cut both documents into cards of 1,200 characters with a 200-character overlap → **441 chunks**, each with an id like `10-K-FY2026#48`.
2. **Search, 3 methods:**
   - **BM25:** keyword ranking
   - **embed:** meaning search with nomic-embed-text vectors, cached on disk
   - **hybrid:** both lists merged with reciprocal rank fusion, score `1/(60+rank)`
3. **Answer:** `llama3.2` gets only the top 5 chunks. The system prompt says: use only the context, cite chunk ids, otherwise reply `NOT FOUND`.

## 1. Retrieval: is the right chunk in the top 5? (hit@5, 10 answerable questions)

| method | 600 | 1,200 | 2,000 |
|---|---|---|---|
| bm25 | 0.8 | **0.9** | **0.9** |
| embed | 0.3 | 0.7 | 0.8 |
| hybrid | 0.8 | 0.8 | 0.8 |

**Misses at size 1,200** (rank = where the right chunk finally appeared):
- **bm25:** K1, revenue (rank 9)
- **embed:** R2 (rank 8), R3 (rank 6), K5 (rank 8)
- **hybrid:** K1 (rank 6), K5 (rank 6)

**Reading it:**
- **BM25 wins on this answer key.** The golden questions reuse the documents' exact wording ("remaining performance obligations", "principal executive offices"), which suits keyword search.
- **Meaning search needs bigger chunks.** At 600 characters a chunk carries too little meaning (0.3). It improves to 0.8 at 2,000.
- **Hybrid is the most stable** (0.8 at every size), but it isn't always better than its parts. For "How many people work at Oracle?", meaning search ranked the right chunk (#48) 1st, while the hybrid dropped it below its neighbours because the keyword list voted for other chunks containing "people" and "work".
- **Recommended setup:** hybrid, chunk size 1,200–2,000, and **top 8 instead of top 5**. Both hybrid misses sat at rank 6.

## 2. Answers (hybrid, chunk size 1,200, top 5)

| id | question (short) | retrieved | correct | cited |
|---|---|---|---|---|
| R1 | partitioned tables | ✅ | ✅ | ❌ |
| R2 | the SH view | ✅ | ✅ | ✅ |
| R3 | materialized views | ✅ | ✅ | ❌ |
| R4 | database version + tool | ✅ | ✅ | ❌ |
| R5 | what SH models | ✅ | ✅ | ✅ |
| K1 | total revenue FY2026 | ❌ | ❌ (said NOT FOUND) | ❌ |
| K2 | employees (141,000) | ✅ | ✅ | ✅ |
| K3 | remaining performance obligations ($638 B) | ✅ | ✅ | ✅ |
| K4 | cloud share of revenue (51%) | ✅ | ✅ | ✅ |
| K5 | executive offices (Austin) | ❌ | ❌ (said NOT FOUND) | ❌ |
| X1 | CEO of the fictional company → must refuse | ✅ | ✅ NOT FOUND | ✅ |
| **Rate** | | **0.82** | **0.82** | **0.55** |

Answers take about 0.1–1 s each on a laptop (a NOT FOUND reply is the fastest).

**Reading it:**
- **Every wrong answer is a search failure, not a made-up answer.** When the right chunk wasn't retrieved (K1, K5), the model said **NOT FOUND** instead of guessing. That's the safe way to fail.
- **Citations are the weak spot (55%).** R1, R3 and R4 are correct but have no `[chunk id]`; the 3B model doesn't always follow that rule. **Fix:** always display the retrieved source ids under the answer (the app has them from `hits`), or use a larger model.

## 3. AI labels for customer comments
- **Input:** 4,500 survey rows from MySQL (`supplementary_demographics`), with 4,295 comments but only **44 unique texts** (DQ-10). We classified the 44 once (44 AI calls instead of 4,295) with a fixed JSON schema:
  - sentiment ∈ {positive, neutral, negative}
  - theme ∈ {price, privacy, affinity card, service, other}
- **Accuracy vs 12 hand labels:** **theme 100% (12/12)** · **sentiment 75% (9/12)**. The model calls polite questions about the card "positive" (the human said neutral) and misses the hidden complaint in "the competitor has better prices".

| theme | negative | neutral | positive | total |
|---|---|---|---|---|
| affinity card | 158 | 403 | 1,266 | **1,827** |
| service | 321 | 0 | 441 | 762 |
| price | 278 | 171 | 228 | 677 |
| privacy | **409** | 0 | 124 | 533 |
| other | 152 | 0 | 344 | 496 |

| affinity card | negative | neutral | positive |
|---|---|---|---|
| no card (0) | 33% | 10% | 57% |
| card (1) | **24%** | 25% | 51% |

**Reading it:** the loyalty card is the #1 topic and mostly positive, and card holders complain less. But Day 2 showed they **spend less** per buyer. Privacy (forms, junk mail) draws the most negative comments.

## Limitations
- The answer key is small: 11 questions, so 1 question = 9–10 percentage points.
- "correct" is a text match (the expected words must appear), not a human judgement.
- Sentiment accuracy comes from only 12 hand labels.
- All results come from one small local model (llama3.2, 3B); a larger model would likely cite more reliably.
