"""Day 3 (experienced) - STARTER: label customer comments with the local AI model.

    python experienced/classify_comments.py      (needs Ollama)

TODO (see the bootcamp plan, Day 3):
  1. Measure accuracy against the 12 hand labels in eval/comment_hand_labels.csv.
  2. Improve the prompt (explain each theme) and measure again.
  3. Does sentiment differ between affinity-card holders and others? Is the difference big enough to matter?
"""
import json
from pathlib import Path

import ollama
import pandas as pd

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
demo = pd.read_csv(ROOT / "data" / "oracle_sh" / "supplementary_demographics.csv")
SCHEMA = {"type": "object", "required": ["sentiment", "theme"], "properties": {
    "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
    "theme": {"type": "string", "enum": ["price", "privacy", "affinity card", "service", "other"]}}}

labels = []
for comment in demo["COMMENTS"].dropna().unique():          # 44 unique texts, not 4,295 rows
    reply = ollama.chat(model="llama3.2", format=SCHEMA, options={"temperature": 0},
                        messages=[{"role": "user", "content": f"Classify this customer comment:\n{comment}"}])
    labels.append({"COMMENTS": comment, **json.loads(reply.message.content)})

demo = demo.merge(pd.DataFrame(labels), on="COMMENTS", how="left")
print(pd.crosstab(demo["theme"], demo["sentiment"]))
print(pd.crosstab(demo["AFFINITY_CARD"], demo["sentiment"], normalize="index").round(2))
demo.to_csv(ROOT / "outputs" / "comments_labelled.csv", index=False)

# TODO 1-3
