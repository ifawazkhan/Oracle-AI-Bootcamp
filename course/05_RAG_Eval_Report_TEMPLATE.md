# Document Q&A evaluation report: TEMPLATE (experienced)

Golden questions: `eval/golden_doc_questions.csv` (10 answerable + 1 that must be refused).

## 1. Retrieval: is the right passage in the top 5? (hit@5)

| Search method | chunk 600 | chunk 1,200 | chunk 2,000 |
|---|---|---|---|
| BM25 (keywords) | | | |
| Embeddings (meaning) | | | |
| Hybrid (RRF) | | | |

Which questions are missed, and why?

## 2. Answers (best setup)

| ID | Retrieved? | Correct? | Cited? | Seconds | Notes |
|---|---|---|---|---|---|
| R1 | | | | | |
| ... | | | | | |
| X1 (must refuse) | – | | – | | |

## 3. Comment labels

Sentiment accuracy and theme accuracy against the 12 hand labels, and 2 examples of disagreements.

## 4. Conclusions

* Best search method and chunk size, and why.
* Top 3 kinds of failure and how you would fix each.
