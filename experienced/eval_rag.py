"""Day 3 (experienced) - STARTER: evaluate document Q&A on the golden questions.

    python experienced/eval_rag.py

TODO (see the bootcamp plan, Day 3):
  1. Compare BM25 only vs embeddings only vs hybrid (needs the mode parameter from rag.py TODO 1).
  2. Compare chunk sizes 600 / 1,200 / 2,000.
  3. Write the results to outputs/rag_eval_report.md (template: course/05_RAG_Eval_Report_TEMPLATE.md).
"""
import pandas as pd

from rag import ROOT, answer

golden = pd.read_csv(ROOT / "eval" / "golden_doc_questions.csv", keep_default_na=False)

rows = []
for _, q in golden.iterrows():
    text, hits = answer(q["question"])
    if q["expected"] == "NOT_FOUND":
        correct = "not found" in text.lower()
    else:
        correct = all(part.lower() in text.lower() for part in q["expected"].split("|"))
    rows.append({
        "id": q["id"],
        "retrieved": q["evidence"] == "" or any(q["evidence"] in h["text"] for h in hits),
        "correct": correct,
        "cited": q["expected"] == "NOT_FOUND" or "#" in text,
    })

report = pd.DataFrame(rows)
print(report.to_string(index=False))
print(report[["retrieved", "correct", "cited"]].mean().round(2))
report.to_csv(ROOT / "outputs" / "rag_eval.csv", index=False)

# TODO 1-3
