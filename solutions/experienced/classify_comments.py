"""Day 3 (experienced) - SOLUTION: label customer comments by sentiment and theme.

    python solutions/experienced/classify_comments.py

Uses the local AI model with a fixed JSON format (structured output) on the 44 UNIQUE comments, then joins the
labels back to all 4,500 survey rows. Without Ollama it falls back to keyword rules, so the pipeline still runs.
Accuracy is measured against 12 hand labels in eval/comment_hand_labels.csv.
"""
import json
from pathlib import Path

import pandas as pd

from rag import CHAT_MODEL, ollama_ok

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
SCHEMA = {"type": "object", "required": ["sentiment", "theme"], "properties": {
    "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
    "theme": {"type": "string", "enum": ["price", "privacy", "affinity card", "service", "other"]}}}
PROMPT = """Classify this customer comment for a sports-equipment retailer.
sentiment: positive, neutral or negative (questions without emotion are neutral).
theme: price (prices, too expensive), privacy (personal data, mailing lists, junk mail, forms),
affinity card (the loyalty card or discount programme), service (staff, store, returns, delivery), other.
Comment: {comment}"""

NEGATIVE = ["lousy", "expensive", "unhappy", "hassle", "pain", "not giving", "forget it", "tired", "junk",
            "complain", "waste", "invasion", "stopped", "remove my name", "threw", "don't like", "better prices"]
POSITIVE = ["love", "great", "thank", "amazing", "impressed", "excellent", "satisfied", "happy", "delighted", "good"]
THEMES = [("privacy", ["privacy", "personal", "form", "remove my name", "junk mail", "promotions"]),
          ("price", ["expensive", "price", "cost"]),
          ("service", ["service", "manager", "instructions", "return", "variety"]),
          ("affinity card", ["affinity", "card", "program", "discount"])]


def rule_label(comment):
    text = comment.lower()
    score = sum(w in text for w in POSITIVE) - sum(w in text for w in NEGATIVE)
    sentiment = "positive" if score > 0 else "negative" if score < 0 else "neutral"
    theme = next((name for name, words in THEMES if any(w in text for w in words)), "other")
    return {"sentiment": sentiment, "theme": theme}


def ai_label(comment):
    import ollama
    reply = ollama.chat(model=CHAT_MODEL, format=SCHEMA, options={"temperature": 0},
                        messages=[{"role": "user", "content": PROMPT.format(comment=comment)}])
    return json.loads(reply.message.content)


use_ai = ollama_ok()
label = ai_label if use_ai else rule_label
demo = pd.read_csv(ROOT / "data" / "oracle_sh" / "supplementary_demographics.csv")
unique = demo["COMMENTS"].dropna().unique()                       # 44 texts instead of 4,295 rows
labels = pd.DataFrame([{"COMMENTS": c, **label(c)} for c in unique])
labels["label_source"] = CHAT_MODEL if use_ai else "keyword rules"

demo = demo.merge(labels, on="COMMENTS", how="left")
print(f"Labelled {len(unique)} unique comments with {labels['label_source'].iloc[0]}\n")
print(pd.crosstab(demo["theme"], demo["sentiment"], margins=True), "\n")
print("Sentiment share by affinity card (0 = no card, 1 = card):")
print(pd.crosstab(demo["AFFINITY_CARD"], demo["sentiment"], normalize="index").round(2), "\n")

hand = pd.read_csv(ROOT / "eval" / "comment_hand_labels.csv").merge(labels, on="COMMENTS", suffixes=("_hand", "_model"))
for field in ("sentiment", "theme"):
    print(f"{field} accuracy vs {len(hand)} hand labels: {(hand[f'{field}_hand'] == hand[f'{field}_model']).mean():.0%}")
wrong = hand[(hand["sentiment_hand"] != hand["sentiment_model"]) | (hand["theme_hand"] != hand["theme_model"])]
if len(wrong):
    print("\nDisagreements:\n" + wrong.to_string(index=False, max_colwidth=60))

out = ROOT / "outputs" / "comments_labelled.csv"
demo.to_csv(out, index=False)
print("\nSaved ->", out)
