"""Regulation retrieval: chunk by article and clause, then hybrid search with a season filter.

Pure Python on purpose (no model download, no network): BM25 and TF-IDF cosine are fused with
reciprocal rank fusion, then a reranker reorders the shortlist. `Reranker` is a Protocol, so a
cross-encoder can replace the default lexical one later without touching the callers.

The corpus is read from a local folder (the FIA text is not redistributed by this repository) or
from the synthetic demo corpus in demo_bundle/rules, whose chunks are flagged `synthetic`.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

ARTICLE = re.compile(r"^\s*(?:ARTICLE|Article)\s+([A-Z]?\d+)\s*[:\-–]\s*(.+?)\s*$")
CLAUSE = re.compile(r"^\s*([A-Z]?\d+(?:\.\d+)+)\s+(.+)$")
TOKEN = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    ["a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this", "to", "was", "were", "what", "when", "which", "who", "will", "with", "may", "must", "shall", "can", "does", "do", "how"]
)


@dataclass(frozen=True)
class RuleChunk:
    id: str  # e.g. "2023:55.10"; this is what an answer cites
    season: int
    article: str
    title: str
    text: str
    synthetic: bool = False


@dataclass(frozen=True)
class Hit:
    chunk: RuleChunk
    score: float


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


def chunk_regulations(text: str, season: int, synthetic: bool = False) -> list[RuleChunk]:
    """Split regulation text into one chunk per numbered clause, carrying its article metadata.

    Text before the first article heading and clause-less article bodies are kept as a single
    chunk per article so nothing is silently dropped.
    """
    chunks: list[RuleChunk] = []
    article, title = "", ""
    clause: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        body = " ".join(s.strip() for s in buffer if s.strip())
        if body and article:
            cid = clause if clause is not None else article
            chunks.append(RuleChunk(f"{season}:{cid}", season, article, title, body, synthetic))
        buffer.clear()

    for line in text.splitlines():
        a = ARTICLE.match(line)
        if a:
            flush()
            article, title, clause = a.group(1), a.group(2), None
            continue
        c = CLAUSE.match(line)
        if c and article:
            flush()
            clause = c.group(1)
            buffer.append(c.group(2))
            continue
        buffer.append(line)
    flush()
    return chunks


def load_chunks_json(path: Path) -> list[RuleChunk]:
    return [RuleChunk(**row) for row in json.loads(path.read_text(encoding="utf-8"))]


def load_local_corpus(folder: Path) -> list[RuleChunk]:
    """Read `<season>.txt` files from a local, git-ignored folder."""
    chunks: list[RuleChunk] = []
    for f in sorted(folder.glob("*.txt")):
        if f.stem.isdigit():
            chunks.extend(chunk_regulations(f.read_text(encoding="utf-8"), int(f.stem)))
    return chunks


class Reranker(Protocol):
    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]: ...


class LexicalReranker:
    """Orders the shortlist by query-term coverage, with a bonus for matching word pairs."""

    def rerank(self, query: str, hits: Sequence[Hit]) -> list[Hit]:
        q = tokenize(query)
        pairs = set(zip(q, q[1:], strict=False))

        def score(h: Hit) -> float:
            toks = tokenize(h.chunk.text + " " + h.chunk.title)
            have = set(toks)
            coverage = sum(1 for t in set(q) if t in have) / max(len(set(q)), 1)
            bigrams = set(zip(toks, toks[1:], strict=False))
            pair_bonus = len(pairs & bigrams) / max(len(pairs), 1)
            return coverage + 0.5 * pair_bonus + 0.01 * h.score

        return sorted(hits, key=score, reverse=True)


class RuleIndex:
    def __init__(
        self,
        chunks: Sequence[RuleChunk],
        reranker: Reranker | None = None,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.chunks = list(chunks)
        self.reranker = reranker or LexicalReranker()
        self.k1, self.b = k1, b
        self._docs = [Counter(tokenize(c.text + " " + c.title)) for c in self.chunks]
        self._lens = [sum(d.values()) for d in self._docs]
        self._avg = (sum(self._lens) / len(self._lens)) if self._lens else 0.0
        df: Counter[str] = Counter()
        for d in self._docs:
            df.update(d.keys())
        n = len(self.chunks)
        self._idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self._norms = [
            math.sqrt(sum((tf * self._idf[t]) ** 2 for t, tf in d.items())) or 1.0
            for d in self._docs
        ]

    def _bm25(self, q: list[str], i: int) -> float:
        d, dl = self._docs[i], self._lens[i]
        s = 0.0
        for t in q:
            tf = d.get(t, 0)
            if tf:
                denom = tf + self.k1 * (1 - self.b + self.b * dl / (self._avg or 1.0))
                s += self._idf[t] * tf * (self.k1 + 1) / denom
        return s

    def _cosine(self, q: list[str], i: int) -> float:
        qc = Counter(q)
        dot = sum(qc[t] * self._idf.get(t, 0) * self._docs[i].get(t, 0) * self._idf.get(t, 0)
                  for t in qc)
        qn = math.sqrt(sum((tf * self._idf.get(t, 0)) ** 2 for t, tf in qc.items())) or 1.0
        return dot / (qn * self._norms[i])

    def search(
        self, query: str, season: int | None = None, k: int = 3, shortlist: int = 10
    ) -> list[Hit]:
        """Top-k chunks. Season filtering happens before ranking, never after."""
        q = tokenize(query)
        ids = [i for i, c in enumerate(self.chunks) if season is None or c.season == season]
        if not q or not ids:
            return []
        by_bm25 = sorted(ids, key=lambda i: self._bm25(q, i), reverse=True)
        by_cos = sorted(ids, key=lambda i: self._cosine(q, i), reverse=True)
        fused: dict[int, float] = {}
        for ranking in (by_bm25, by_cos):
            for rank, i in enumerate(ranking):
                fused[i] = fused.get(i, 0.0) + 1.0 / (60 + rank + 1)
        candidates = sorted(
            (i for i in ids if self._bm25(q, i) > 0 or self._cosine(q, i) > 0),
            key=lambda i: fused[i], reverse=True,
        )[:shortlist]
        hits = [Hit(self.chunks[i], fused[i]) for i in candidates]
        return self.reranker.rerank(query, hits)[:k]
