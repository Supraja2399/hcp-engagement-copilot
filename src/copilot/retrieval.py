"""Offline TF-IDF retrieval over the local synthetic KB.

This is an honest stand-in for vector search: pure-Python TF-IDF with cosine
similarity over local documents. It is NOT pgvector or vector search, and the
README says so.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .schemas import RetrievedDoc

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common words carry no retrieval signal; dropping them keeps unknown-topic
# queries (e.g. about a drug not in the KB) from matching on stopwords alone.
STOPWORDS = frozenset("""
a an the and or of to in on for with by is are was were be been it its this
that what when where who how can could should would do does did i me my we
you your he she they them his her their our us at as from into about tell
me please give get want need know is there are any some all not no yes
""".split())


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _query_tokens(text: str) -> list[str]:
    return [t for t in _tokens(text) if t not in STOPWORDS]


class TfIdfRetriever:
    def __init__(self, docs_path: str | Path):
        docs_path = Path(docs_path)
        self.docs: list[dict] = json.loads(docs_path.read_text())
        self._doc_tokens: list[list[str]] = [
            _tokens(d["title"] + " " + d["text"]) for d in self.docs
        ]
        n = len(self.docs)
        df: dict[str, int] = {}
        for toks in self._doc_tokens:
            for tok in set(toks):
                df[tok] = df.get(tok, 0) + 1
        self._idf = {tok: math.log((n + 1) / (count + 1)) + 1.0
                     for tok, count in df.items()}
        self._doc_vecs: list[dict[str, float]] = []
        for toks in self._doc_tokens:
            tf: dict[str, float] = {}
            for tok in toks:
                tf[tok] = tf.get(tok, 0.0) + 1.0
            vec = {tok: (count / len(toks)) * self._idf.get(tok, 1.0)
                   for tok, count in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self._doc_vecs.append({tok: v / norm for tok, v in vec.items()})

    def search(self, query: str, top_k: int = 3,
               categories: list[str] | None = None) -> list[RetrievedDoc]:
        qtok = _query_tokens(query)
        if not qtok:
            return []
        qtf: dict[str, float] = {}
        for tok in qtok:
            qtf[tok] = qtf.get(tok, 0.0) + 1.0
        qvec = {tok: (c / len(qtok)) * self._idf.get(tok, 1.0)
                for tok, c in qtf.items()}
        qnorm = math.sqrt(sum(v * v for v in qvec.values())) or 1.0
        qvec = {tok: v / qnorm for tok, v in qvec.items()}

        scored: list[tuple[float, dict]] = []
        for doc, vec in zip(self.docs, self._doc_vecs):
            if categories and doc["category"] not in categories:
                continue
            score = sum(qvec.get(tok, 0.0) * w for tok, w in vec.items())
            scored.append((score, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        results: list[RetrievedDoc] = []
        for score, doc in scored[:top_k]:
            if score <= 0:
                continue
            results.append(RetrievedDoc(
                doc_id=doc["id"], title=doc["title"],
                category=doc["category"], score=round(score, 4),
                snippet=doc["text"][:400],
            ))
        return results

    def get_doc(self, doc_id: str) -> dict | None:
        for doc in self.docs:
            if doc["id"] == doc_id:
                return doc
        return None

    def doc_ids(self) -> set[str]:
        return {d["id"] for d in self.docs}


def default_retriever() -> TfIdfRetriever:
    here = Path(__file__).resolve()
    docs_path = here.parent.parent.parent / "data" / "docs.json"
    return TfIdfRetriever(docs_path)
