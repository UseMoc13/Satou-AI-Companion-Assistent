"""Optional on-device embeddings for the Satou Knowledge Store (v5.9).

Embeddings index *existing source excerpts*, not personal memories or
verified facts. Indexing is explicit, local Ollama only, and idempotent.
There is no background activity, internet search, or automatic training.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
import time
from dataclasses import dataclass

from satou.memory.knowledge import KnowledgeHit, KnowledgeStore, _knowledge_rank

MAX_BATCH = 12
MAX_DIMENSIONS = 4096
MAX_TEXT = 700
MAX_SCAN = 4096
MAX_MODEL_LENGTH = 120
MAX_QUERY_LENGTH = 220


def _model_name(model: str) -> str:
    if not isinstance(model, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,119}", model):
        raise ValueError("Nama model embedding tidak valid")
    return model


def _normalize(values) -> tuple[float, ...]:
    if (not isinstance(values, (list, tuple))
            or not 2 <= len(values) <= MAX_DIMENSIONS):
        raise ValueError("Embedding kosong atau dimensi di luar batas")
    normalized = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Embedding berisi data non-numerik")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Embedding berisi nilai tidak finite")
        normalized.append(number)
    length = math.sqrt(sum(v * v for v in normalized))
    if length < 1e-10 or not math.isfinite(length):
        raise ValueError("Embedding harus mempunyai panjang vektor positif")
    return tuple(v / length for v in normalized)


@dataclass(frozen=True)
class SemanticStats:
    indexed: int
    pending: int


class SemanticKnowledgeIndex:
    """Uses the same SQLite database without changing existing evidence rows.

    Vector and text search are separate; hybrid ranking is a small bounded
    reciprocal-rank fusion. No graph/content consolidation is implied.
    """

    def __init__(self, store: KnowledgeStore):
        self.store = store
        with store._connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS knowledge_embeddings ("
                "knowledge_id INTEGER NOT NULL REFERENCES knowledge_items(id) "
                "ON DELETE CASCADE, "
                "model TEXT NOT NULL, dimensions INTEGER NOT NULL, "
                "vector_json TEXT NOT NULL, created_at INTEGER NOT NULL, "
                "PRIMARY KEY (knowledge_id,model))"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS knowledge_embeddings_model "
                "ON knowledge_embeddings(model)"
            )

    def stats(self, model: str) -> SemanticStats:
        model = _model_name(model)
        with self.store._connect() as db:
            row = db.execute(
                "SELECT (SELECT COUNT(*) FROM knowledge_embeddings "
                "WHERE model=?), "
                "(SELECT COUNT(*) FROM knowledge_items k WHERE NOT EXISTS "
                "(SELECT 1 FROM knowledge_embeddings e "
                "WHERE e.knowledge_id=k.id AND e.model=?))", (model, model)
            ).fetchone()
        return SemanticStats(int(row[0]), int(row[1]))

    def index_pending(self, embedder, model: str, *, limit: int = 10) -> int:
        """Embed up to limit missing items; commit only after batch validation.

        Atomic indexing prevents half-saved / wrong-dimension vectors.
        Repeated calls do not re-embed existing items.
        """
        model = _model_name(model)
        if not isinstance(limit, int) or not 1 <= limit <= MAX_BATCH:
            raise ValueError("Batas indexing harus antara 1-12 catatan")
        with self.store._connect() as db:
            existing = db.execute(
                "SELECT dimensions FROM knowledge_embeddings "
                "WHERE model=? LIMIT 1", (model,)
            ).fetchone()
            missing = db.execute(
                "SELECT k.id,k.title,k.excerpt "
                "FROM knowledge_items k WHERE NOT EXISTS "
                "(SELECT 1 FROM knowledge_embeddings e "
                "WHERE e.knowledge_id=k.id AND e.model=?) "
                "ORDER BY k.id LIMIT ?", (model, limit)
            ).fetchall()
        if not missing:
            return 0

        texts = [(title + "\n" + excerpt)[:MAX_TEXT]
                 for _, title, excerpt in missing]
        vectors = embedder.embed_many(model, texts)
        if (not isinstance(vectors, (list, tuple))
                or len(vectors) != len(missing)):
            raise ValueError("Jumlah hasil embedding tidak cocok dengan sumber")

        normalized = [_normalize(v) for v in vectors]
        dimensions = len(normalized[0])
        if any(len(vector) != dimensions for vector in normalized):
            raise ValueError("Embedding memiliki dimensi berbeda dalam satu batch")
        if existing is not None and int(existing[0]) != dimensions:
            raise ValueError("Dimensi model embedding berubah; perlu indeks model baru")

        now = int(time.time())
        with self.store._connect() as db:
            if db.execute(
                    "SELECT 1 FROM knowledge_embeddings WHERE model=? "
                    "AND dimensions<>? LIMIT 1", (model, dimensions)
            ).fetchone():
                raise ValueError("Dimensi indeks embedding lama tidak cocok")
            for (ident, _, _), vector in zip(missing, normalized):
                db.execute(
                    "INSERT OR IGNORE INTO knowledge_embeddings "
                    "(knowledge_id,model,dimensions,vector_json,created_at) "
                    "VALUES(?,?,?,?,?)",
                    (ident, model, dimensions, json.dumps(vector), now)
                )
        return len(missing)

    def semantic_search(self, query: str, embedder, model: str, *,
                        limit: int = 3, min_similarity: float = 0.25,
                        include_stale: bool = True) -> list[KnowledgeHit]:
        """Cosine search through a bounded set of indexed local evidence."""
        model = _model_name(model)
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= MAX_QUERY_LENGTH:
            return []
        if not isinstance(limit, int) or not 1 <= limit <= 5:
            raise ValueError("Batas hasil semantic harus antara 1-5")
        if not isinstance(min_similarity, (int, float)) or not -1 <= min_similarity <= 1:
            raise ValueError("Batas cosine similarity tidak valid")
        # Avoid starting/loading Ollama if there are no indexed vectors.
        if not self.stats(model).indexed:
            return []
        query_vector = _normalize(embedder.embed(model, query.strip()))
        now = int(time.time())
        with self.store._connect() as db:
            sql = (
                "SELECT k.title,k.excerpt,"
                "(SELECT s.url FROM knowledge_sources s "
                " WHERE s.knowledge_id=k.id ORDER BY s.id LIMIT 1),"
                "k.created_at,k.fresh_until,"
                "(SELECT COUNT(*) FROM knowledge_sources s "
                " WHERE s.knowledge_id=k.id),"
                "e.dimensions,e.vector_json "
                "FROM knowledge_embeddings e JOIN knowledge_items k "
                "ON k.id=e.knowledge_id WHERE e.model=?"
            )
            if not include_stale:
                sql += " AND k.fresh_until > ?"
            sql += " ORDER BY e.knowledge_id LIMIT ?"
            params = [model]
            if not include_stale:
                params.append(now)
            params.append(MAX_SCAN)
            rows = db.execute(sql, params).fetchall()
        hits = []
        for title, excerpt, url, created, fresh, count, dims, vector_json in rows:
            if int(dims) != len(query_vector):
                continue
            try:
                vector = _normalize(json.loads(vector_json))
            except (ValueError, TypeError, OverflowError):
                continue
            similarity = sum(a * b for a, b in zip(query_vector, vector))
            if similarity < min_similarity:
                continue
            hits.append((
                similarity,
                KnowledgeHit(str(title), str(excerpt), str(url),
                             int(created), int(fresh), int(count),
                             -float(similarity))
            ))
        hits.sort(key=lambda pair: pair[0], reverse=True)
        return [hit for _, hit in hits[:limit]]

    def hybrid_search(self, query: str, embedder, model: str, *,
                      limit: int = 3, include_stale: bool = True
                      ) -> list[KnowledgeHit]:
        """Fuse existing lexical ranking with semantic results safely.

        The original exact subject remains ahead of related titles when the
        user named it explicitly; semantic recall helps paraphrased queries.
        Ollama failure can be handled by the caller as a lexical fallback.
        """
        if not isinstance(limit, int) or not 1 <= limit <= 5:
            raise ValueError("Batas hasil hybrid harus antara 1-5")
        lexical = self.store.search(
            query, limit=5, include_stale=include_stale,
        )
        semantic = self.semantic_search(
            query, embedder, model, limit=5, include_stale=include_stale,
        )
        # A strong lexical match establishes the *named subject* of the
        # question. Cosine similarity alone cannot establish identity:
        # unrelated games, people, libraries, etc. can share a theme.
        # Avoid injecting semantic-only candidates that lack all query
        # subject terms (knowledge rank 8). With no strong lexical anchor,
        # keep semantic-only recall for paraphrases without word overlap.
        anchored_subject = any(
            _knowledge_rank(query, hit)[0] <= 3 for hit in lexical
        )
        merged: dict[tuple[str, str], tuple[KnowledgeHit, float]] = {}
        for hits, weight in ((lexical, 1.3), (semantic, 1.0)):
            for rank, hit in enumerate(hits, 1):
                if anchored_subject and _knowledge_rank(query, hit)[0] >= 8:
                    continue
                key = (hit.url, hit.excerpt)
                old = merged.get(key)
                score = weight / (12 + rank)
                merged[key] = (hit, score + (old[1] if old else 0))
        ranked = list(merged.values())
        ranked.sort(key=lambda pair: (
            # If query clearly names an existing subject, maintain exact
            # title relevance, so a sequel does not displace the base item.
            0 if _knowledge_rank(query, pair[0])[0] <= 3 else 1,
            -pair[1],
            _knowledge_rank(query, pair[0])[0],
            pair[0].title.casefold(),
        ))
        return [hit for hit, _ in ranked[:limit]]
