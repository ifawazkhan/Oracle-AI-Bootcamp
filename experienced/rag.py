"""Day 3 (experienced) - STARTER: document Q&A over Oracle's SH README + Oracle's FY2026 10-K.

    python experienced/rag.py          (needs Ollama: ollama pull llama3.2 nomic-embed-text)

TODO (see the bootcamp plan, Day 3):
  1. Make search() take a mode: "bm25", "embed" or "hybrid", so eval_rag.py can compare them.
  2. Make the chunk size a parameter (try 600 / 1,200 / 2,000) and cache vectors per chunk size.
  3. Fall back gracefully when Ollama is not running (BM25 only + show the best passage).
"""
import re
from pathlib import Path

import numpy as np
import ollama
from bs4 import BeautifulSoup
from rank_bm25 import BM25Okapi

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DOCS, OUT = ROOT / "docs", ROOT / "outputs"
OUT.mkdir(exist_ok=True)


def html_text(path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in soup(["script", "style", "ix:header"]):     # drop hidden XBRL data
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def chunk(text, source, size=1200, overlap=200):
    return [{"id": f"{source}#{n}", "text": text[i:i + size]}
            for n, i in enumerate(range(0, len(text), size - overlap))]


docs = (chunk((DOCS / "sh_README.md").read_text(encoding="utf-8"), "SH-README")
        + chunk(html_text(DOCS / "oracle_10k_fy2026.htm"), "10-K-FY2026"))


def tokens(s):
    return re.findall(r"[a-z0-9]+", s.lower())


bm25 = BM25Okapi([tokens(d["text"]) for d in docs])


def embed(texts, prefix):
    vectors = []
    for i in range(0, len(texts), 32):
        batch = [prefix + t for t in texts[i:i + 32]]
        vectors += ollama.embed(model="nomic-embed-text", input=batch).embeddings
    v = np.array(vectors)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


CACHE = OUT / "doc_vectors_starter.npy"        # delete it if you change documents or chunk size
if CACHE.exists() and len(np.load(CACHE)) == len(docs):
    doc_vecs = np.load(CACHE)
else:
    doc_vecs = embed([d["text"] for d in docs], "search_document: ")
    np.save(CACHE, doc_vecs)


def search(question, k=5, pool=30):
    keyword = np.argsort(bm25.get_scores(tokens(question)))[::-1][:pool]
    meaning = np.argsort(doc_vecs @ embed([question], "search_query: ")[0])[::-1][:pool]
    fused = {}
    for ranking in (keyword, meaning):          # reciprocal rank fusion (RRF)
        for rank, i in enumerate(ranking):
            fused[i] = fused.get(i, 0) + 1 / (60 + rank)
    return [docs[i] for i in sorted(fused, key=fused.get, reverse=True)[:k]]


SYSTEM = ("You answer questions about Oracle documents. Use ONLY the context. "
          "After each fact, cite the chunk id in square brackets, e.g. [10-K-FY2026#342]. "
          "If the context does not contain the answer, reply exactly: NOT FOUND")


def answer(question):
    hits = search(question)
    context = "\n\n".join(f"[{h['id']}] {h['text']}" for h in hits)
    reply = ollama.chat(model="llama3.2", options={"temperature": 0, "num_ctx": 4096}, messages=[
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}])
    return reply.message.content, hits


if __name__ == "__main__":
    print(len(docs), "chunks")
    text, hits = answer("What were Oracle's total revenues in fiscal 2026?")
    print(text, "\nSources:", [h["id"] for h in hits])
