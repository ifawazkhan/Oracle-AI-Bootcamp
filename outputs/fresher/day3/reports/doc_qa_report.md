# Day 3 report: Ask your documents

![RAG flow](../charts/rag_flow.png)

## What was built
A document Q&A assistant over Oracle's SH README (`docs/sh_README.md`, 18 sections):
1. **Search (TF-IDF):** finds the 3 sections that share the most specific words with the question.
2. **Answer (llama3.2, local, temperature 0):** may use **only** those sections, must cite them as `[S1]`, and must say "I could not find this in the documents" when the answer is missing.

## Golden-question results (`golden_results.csv`)

| ID | Question | Right section found | Cited | Correct |
|---|---|---|---|---|
| R1 | Which SH tables are partitioned? | ✅ | ✅ | ✅ costs, sales |
| R2 | Which view does SH include? | ✅ | ✅ | ✅ profits |
| R3 | Name the SH materialized views | ✅ | ✅ | ✅ cal_month_sales_mv, fweek_pscat_sales_mv |
| R4 | Database version and tool for the install? | ✅ | ✅ | ✅ 19c, SQLcl |
| R5 | What does the SH schema model? | ❌ | ❌ | ❌ |
| X1 | CEO of the fictional SH company? | n/a | n/a | ✅ refused |

**Score: 5 of 6 correct; search found the right section for 4 of 5.**

**Why R5 fails:** the README says "model**s**", the question says "model". TF-IDF matches exact words only, so the only shared words are "SH" and "schema", which are in almost every section. Search returns 3 wrong sections and the AI correctly refuses. Asking with "models" gives the right answer. Fixes: stemming or meaning-based search (embeddings).

## Customer comments (keyword rules)
4,295 comments (44 unique texts) were tagged with keyword rules: Positive 1,584 · Other 842 · Question 756 · Price 699 · Privacy 414 · no comment 205.

Rules got some wrong because they match words, not meaning:

| Comment (shortened) | Rule tag | Really |
|---|---|---|
| "Thank you! But I am very unhappy with all the junk mail…" | Positive | Complaint |
| "A great program but … don't ask too many personal questions." | Positive | Privacy |
| "…never get the items at the sale price." | Price | Convenience complaint |
| "…the more times I am impressed. Don't change anything" | Other | Positive |

Affinity-card holders ask more questions (28% vs 13%) and mention price slightly more often (19% vs 14%).

## Lesson
The AI is only as good as the search that feeds it: R5 failed in the **search**, not in the AI. Refusing ("not found") is the correct behaviour when the evidence is missing.
