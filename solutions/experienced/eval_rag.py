"""Day 3 (experienced) - SOLUTION: evaluate retrieval and answers on the golden questions.

    python solutions/experienced/eval_rag.py

1. Retrieval grid: hit@5 for every search mode x chunk size (embeddings need Ollama).
2. Answer quality with the default setup (needs Ollama): correct, cited, refused, seconds.
Writes outputs/rag_retrieval_grid.csv, outputs/rag_answers.csv and outputs/rag_eval_report.md.
"""
import time

import pandas as pd

from rag import OUT, ROOT, DocIndex, answer, ollama_ok

golden = pd.read_csv(ROOT / "eval" / "golden_doc_questions.csv", keep_default_na=False)
answerable = golden[golden["expected"] != "NOT_FOUND"]


def matches(text, expected):
    text = text.lower()
    if expected == "NOT_FOUND":
        return "not found" in text or "could not find" in text
    return all(part.lower() in text for part in expected.split("|"))


# 1. Retrieval grid
grid = []
for size in (600, 1200, 2000):
    index = DocIndex(size, overlap=size // 6)
    for mode in index.modes():
        for _, q in answerable.iterrows():
            ranked = index.rank(q["question"], mode)
            first = next((r for r, i in enumerate(ranked) if q["evidence"] in index.chunks[i]["text"]), None)
            grid.append({"chunk_size": size, "mode": mode, "id": q["id"],
                         "rank": None if first is None else first + 1,
                         "hit@5": first is not None and first < 5})
grid = pd.DataFrame(grid)
grid.to_csv(OUT / "rag_retrieval_grid.csv", index=False)
hit_table = grid.pivot_table(index="mode", columns="chunk_size", values="hit@5", aggfunc="mean").round(2)
print("Retrieval hit@5 (share of the 10 answerable golden questions):\n", hit_table, "\n")
misses = grid[(grid["chunk_size"] == 1200) & ~grid["hit@5"]]
print("Misses at chunk size 1200:\n", misses.to_string(index=False) if len(misses) else "none", "\n")

# 2. Answer quality
report = ["# RAG evaluation report", "", "## Retrieval hit@5", "", hit_table.to_string(), ""]
if ollama_ok():
    rows = []
    for _, q in golden.iterrows():
        start = time.perf_counter()
        text, hits = answer(q["question"])
        rows.append({"id": q["id"], "retrieved": q["expected"] == "NOT_FOUND" or any(q["evidence"] in h["text"] for h in hits),
                     "correct": matches(text, q["expected"]),
                     "cited": q["expected"] == "NOT_FOUND" or "#" in text,
                     "seconds": round(time.perf_counter() - start, 1), "answer": text[:160]})
    answers = pd.DataFrame(rows)
    answers.to_csv(OUT / "rag_answers.csv", index=False)
    print(answers.drop(columns="answer").to_string(index=False))
    print(answers[["retrieved", "correct", "cited"]].mean().round(2))
    report += ["## Answers (hybrid, chunk 1200)", "", answers.drop(columns="answer").to_string(index=False), "",
               answers[["retrieved", "correct", "cited", "seconds"]].mean().round(2).to_string()]
else:
    print("Ollama is not running: skipped embeddings and answer grading (start Ollama and run again).")
    report += ["Answer grading skipped: Ollama was not running."]

(OUT / "rag_eval_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
print("Report ->", OUT / "rag_eval_report.md")
