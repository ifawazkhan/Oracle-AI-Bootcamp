"""Day 4 (experienced) - SOLUTION: grade the assistant on 15 mixed questions.

    python solutions/experienced/eval_assistant.py      (needs Ollama for the data questions)

Checks: right route? expected value in the table / answer? Records seconds and errors per question.
Writes outputs/assistant_eval.csv.
"""
import sys

import pandas as pd

from assistant import ROOT, ask, ollama_ok

if not ollama_ok():
    sys.exit("Start Ollama first (ollama run llama3.2): the data questions need the local AI model.")

tests = pd.read_csv(ROOT / "eval" / "assistant_test_questions.csv")
rows = []
for _, t in tests.iterrows():
    try:
        r = ask(t["question"])
        shown = r["table"].to_csv(index=False) if r["type"] == "data" else r["answer"]
        if t["expected"] == "NOT_FOUND":
            correct = "not found" in shown.lower()
        else:
            correct = all(part.lower() in shown.lower() for part in t["expected"].split("|"))
        rows.append({"id": t["id"], "route_ok": r["type"] == t["route"], "correct": correct,
                     "seconds": r["seconds"], "error": ""})
    except Exception as err:                       # a failed question is a result, not a crash
        rows.append({"id": t["id"], "route_ok": False, "correct": False, "seconds": None, "error": str(err)[:120]})

report = pd.DataFrame(rows)
print(report.to_string(index=False))
print(f"\nRoute accuracy: {report['route_ok'].mean():.0%} | Answer accuracy: {report['correct'].mean():.0%}"
      f" | Median seconds: {report['seconds'].median()}")
report.to_csv(ROOT / "outputs" / "assistant_eval.csv", index=False)
