"""Experienced Day 4 - evaluate InsightDock (Oracle SH mode) on the 15 assistant test questions.

    ./experienced/insightdock/run_eval.sh          (uses InsightDock's own Python and settings)

Runs each question exactly the way oracle_app.py does: the model routes it to DATA or DOCS;
data -> InsightDock writes SQL, its read-only policy validates it, MySQL runs it;
docs -> hybrid search over the Oracle documents + grounded answer with chunk ids.
The model (gpt-5-mini) has no temperature setting, so answers vary: every question is asked EVAL_RUNS times
(default 3) in each setup: "without hints" (plain InsightDock SQL, top 5 chunks), "with hints" (Oracle SQL
hints, top 5) and "final" (hints + top 8 chunks, the app's default). EVAL_SETUPS picks setups, e.g. "final".
Writes outputs/experienced/day4/reports/assistant_eval.csv: one row per run x setup x question.
"""
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd

INSIGHTDOCK = Path(os.environ.get("INSIGHTDOCK_DIR", Path.home() / "project_batch_5"))
BOOTCAMP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(INSIGHTDOCK))

from chatbot import oracle_docs                     # noqa: E402
from chatbot.config import Settings                 # noqa: E402
from chatbot.db import Database                     # noqa: E402
from chatbot.llm import ChatModel                   # noqa: E402
from chatbot.service import ChatService             # noqa: E402

OUT = BOOTCAMP / "outputs" / "experienced" / "day4" / "reports"
OUT.mkdir(parents=True, exist_ok=True)


def numbers(text):
    return [float(n.replace(",", "")) for n in re.findall(r"-?\d[\d,]*\.?\d*", str(text))]


def data_correct(rows, expected):
    """Expected text appears in a cell, or a number in the result matches it (to the shown precision)."""
    cells = [str(v) for row in rows for v in row]
    if any(expected.lower() in c.lower() for c in cells):
        return True
    try:
        target = float(expected)
    except ValueError:
        return False
    tolerance = 0.05 if "." in expected else 1
    return any(abs(n - target) < tolerance for c in cells for n in numbers(c))


def docs_correct(text, expected):
    text = text.lower()
    if expected == "NOT_FOUND":
        return "not found" in text
    return all(part.lower() in text for part in expected.split("|"))


def main():
    settings = Settings.from_env()
    assert settings.database == "oracle_sh" and not settings.allow_mutations, "run via run_eval.sh"
    hinted = oracle_docs.OracleChatModel(settings)
    setups = {"without hints": (ChatModel(settings), 5), "with hints": (hinted, 5), "final": (hinted, 8)}
    wanted = os.getenv("EVAL_SETUPS", "without hints,with hints").split(",")
    setups = {name: setups[name] for name in wanted}
    service = ChatService(settings, Database(settings))
    schema = service.scoped_schema(service.database.discover_schema())
    index = oracle_docs.default_index()
    questions = pd.read_csv(BOOTCAMP / "eval" / "assistant_test_questions.csv", keep_default_na=False)

    rows = []
    runs = int(os.getenv("EVAL_RUNS", "3"))
    for run in range(1, runs + 1):
        for setup, (model, k) in setups.items():
            for q in questions.itertuples():
                rows.append(ask(q, run, setup, model, service, schema, index, k))

    report = pd.DataFrame(rows)
    report.to_csv(OUT / os.getenv("EVAL_FILE", "assistant_eval.csv"), index=False)
    summary = report.groupby("setup").agg(route_ok=("route_ok", "mean"), correct=("correct", "mean"),
                                          median_s=("seconds", "median"), max_s=("seconds", "max")).round(2)
    print(summary.to_string())


def ask(q, run, setup, model, service, schema, index, k):
    """Ask one question the way oracle_app.py does; return one result row (errors are recorded, not raised)."""
    start = time.perf_counter()
    row = {"run": run, "setup": setup, "id": q.id, "question": q.question,
           "expected_route": q.route, "expected": q.expected}
    try:
        row["route"] = oracle_docs.route(model, q.question)
        if row["route"] == "docs":
            result = oracle_docs.answer(model, q.question, index, k)
            row.update(answer=result["text"], sources=" ".join(result["sources"]),
                       correct=docs_correct(result["text"], q.expected),
                       cited=q.expected == "NOT_FOUND" or bool(re.search(r"\[[^\]]*#\d+\]", result["text"])))
        else:
            row["sql"], intent = model.generate(q.question, schema, [])
            result = service.execute(service.propose(row["sql"], schema, intent))
            row.update(answer="; ".join(", ".join(str(v) for v in r) for r in result.rows[:3]),
                       correct=data_correct(result.rows, q.expected), cited=True)   # data answers show their SQL
    except Exception as exc:                         # record the failure, keep evaluating
        row.update(answer=f"ERROR: {type(exc).__name__}: {exc}"[:300], correct=False, cited=False)
    row["route_ok"] = row.get("route") == q.route
    row["seconds"] = round(time.perf_counter() - start, 1)
    print(f"run {run} {setup:13} {q.id:3} {row.get('route', '?'):4} ok={row['correct']!s:5} "
          f"{row['seconds']:5.1f}s  {row['answer'][:60]!r}")
    return row


if __name__ == "__main__":
    main()
