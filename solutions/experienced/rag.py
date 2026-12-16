"""Day 3 (experienced) - SOLUTION: document Q&A over Oracle's SH README and Oracle's FY2026 Form 10-K.

    python solutions/experienced/rag.py "What were Oracle's total revenues in fiscal 2026?"

Search modes
  bm25    keyword ranking (exact words)              - always available
  embed   meaning-based ranking (nomic-embed-text)   - needs Ollama
  hybrid  both, merged with reciprocal rank fusion   - needs Ollama (default)
Without Ollama everything still runs: search falls back to BM25 and answer() returns the best passage.
"""
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from bs4 import BeautifulSoup
from rank_bm25 import BM25Okapi

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DOCS, OUT = ROOT / "docs", ROOT / "outputs"
CHAT_MODEL, EMBED_MODEL = "llama3.2", "nomic-embed-text"
SYSTEM = ("You answer questions about Oracle documents. Use ONLY the context. "
          "After each fact, cite the chunk id in square brackets, e.g. [10-K-FY2026#342]. "
          "If the context does not contain the answer, reply exactly: NOT FOUND")


@lru_cache(maxsize=1)
def ollama_ok():
    """True when the Ollama app is running (checked once per process)."""
    try:
        import ollama
        ollama.list()
        return True
    except Exception:
        return False


def html_text(path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in soup(["script", "style", "ix:header"]):      # ix:header = hidden XBRL data
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


@lru_cache(maxsize=1)
def load_sources():
    return {"SH-README": (DOCS / "sh_README.md").read_text(encoding="utf-8"),
            "10-K-FY2026": html_text(DOCS / "oracle_10k_fy2026.htm")}


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def embed(texts, prefix):
    import ollama
    vectors = []
    for i in range(0, len(texts), 32):
        batch = [prefix + t for t in texts[i:i + 32]]
        vectors += ollama.embed(model=EMBED_MODEL, input=batch).embeddings
    v = np.array(vectors, dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


class DocIndex:
    """Chunks + BM25 index + (optional) cached embedding vectors for one chunk size."""

    def __init__(self, size=1200, overlap=200):
        self.size, self.overlap = size, overlap
        self.chunks = [{"id": f"{name}#{n}", "text": text[i:i + size]}
                       for name, text in load_sources().items()
                       for n, i in enumerate(range(0, len(text), size - overlap))]
        self.bm25 = BM25Okapi([tokens(c["text"]) for c in self.chunks])
        self.vectors = self._vectors() if ollama_ok() else None

    def _vectors(self):
        cache = OUT / f"doc_vectors_{self.size}_{self.overlap}.npy"
        if cache.exists():
            vectors = np.load(cache)
            if len(vectors) == len(self.chunks):
                return vectors
        vectors = embed([c["text"] for c in self.chunks], "search_document: ")
        OUT.mkdir(exist_ok=True)
        np.save(cache, vectors)
        return vectors

    def modes(self):
        return ["bm25", "embed", "hybrid"] if self.vectors is not None else ["bm25"]

    def rank(self, question, mode="hybrid", pool=50):
        keyword = list(np.argsort(self.bm25.get_scores(tokens(question)))[::-1][:pool])
        if mode == "bm25" or self.vectors is None:
            return keyword
        meaning = list(np.argsort(self.vectors @ embed([question], "search_query: ")[0])[::-1][:pool])
        if mode == "embed":
            return meaning
        fused = {}
        for ranking in (keyword, meaning):                     # reciprocal rank fusion (RRF)
            for rank, i in enumerate(ranking):
                fused[i] = fused.get(i, 0) + 1 / (60 + rank)
        return sorted(fused, key=fused.get, reverse=True)

    def search(self, question, k=5, mode="hybrid"):
        return [self.chunks[i] for i in self.rank(question, mode)[:k]]


@lru_cache(maxsize=1)
def default_index():
    return DocIndex()


def answer(question, index=None, k=5, mode="hybrid"):
    """Return (answer_text, hits). The answer cites chunk ids or says NOT FOUND."""
    index = index or default_index()
    hits = index.search(question, k, mode)
    if not ollama_ok():
        best = hits[0]
        return (f"[search-only mode - start Ollama for written answers] Best passage [{best['id']}]: "
                f"{best['text'][:400]}"), hits
    import ollama
    context = "\n\n".join(f"[{h['id']}] {h['text']}" for h in hits)
    reply = ollama.chat(model=CHAT_MODEL, options={"temperature": 0, "num_ctx": 4096}, messages=[
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}])
    return reply.message.content.strip(), hits


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "What were Oracle's total revenues in fiscal 2026?"
    index = default_index()
    print(f"{len(index.chunks)} chunks | search modes: {', '.join(index.modes())} | Ollama: {ollama_ok()}")
    text, hits = answer(question, index)
    print(f"\nQ: {question}\nA: {text}\nSources: {[h['id'] for h in hits]}")
