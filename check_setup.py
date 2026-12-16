"""Day 0 - check that this laptop is ready for the bootcamp.

    python check_setup.py
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OK, WARN, BAD = "OK  ", "WARN", "BAD "
problems = 0


def report(status, message):
    global problems
    problems += status == BAD
    print(f"[{status}] {message}")


report(OK if sys.version_info >= (3, 11) else BAD, f"Python {sys.version.split()[0]} (need 3.11+)")

FRESHER = ["pandas", "matplotlib", "sklearn", "ollama"]
EXPERIENCED = ["duckdb", "bs4", "rank_bm25", "numpy", "streamlit"]
for name in FRESHER:
    report(OK if importlib.util.find_spec(name) else BAD, f"package {name} (both tracks)")
for name in EXPERIENCED:
    report(OK if importlib.util.find_spec(name) else WARN, f"package {name} (experienced track)")

EXPECTED_ROWS = {"sales": 918843, "costs": 82112, "customers": 55500, "supplementary_demographics": 4500,
                 "times": 1826, "promotions": 503, "products": 72, "countries": 35, "channels": 5}
for table, rows in EXPECTED_ROWS.items():
    path = ROOT / "data" / "oracle_sh" / f"{table}.csv"
    if not path.exists():
        report(BAD, f"missing {path.relative_to(ROOT)} -> run: python get_oracle_sh_data.py")
        continue
    with open(path, encoding="utf-8") as f:
        found = sum(1 for _ in f) - 1
    report(OK if found == rows else BAD, f"{table}.csv: {found:,} rows (expected {rows:,})")

for doc in ["sh_README.md", "oracle_10k_fy2026.htm"]:
    report(OK if (ROOT / "docs" / doc).exists() else BAD, f"docs/{doc}")

try:
    import ollama
    models = [m.model for m in ollama.list().models]
    report(OK, "Ollama is running")
    for wanted, status in [("llama3.2", BAD), ("nomic-embed-text", WARN)]:
        have = any(m.startswith(wanted) for m in models)
        report(OK if have else status, f"model {wanted}" + ("" if have else f" -> run: ollama pull {wanted}"))
except Exception:
    report(WARN, "Ollama not reachable: install it from https://ollama.com/download and start the app "
                 "(notebooks still run in search-only mode)")

print("\nReady for Day 1!" if problems == 0 else f"\n{problems} problem(s) to fix before Day 1.")
sys.exit(1 if problems else 0)
