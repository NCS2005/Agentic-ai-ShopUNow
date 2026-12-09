"""One persistent Chroma collection holding all 48 FAQs, filtered by metadata at query time.

Key properties
- Stable IDs (HR-01 ... SHP-12) are the Chroma record IDs, so rebuilding uses upsert and never
  creates duplicates; IDs that disappeared from the dataset are deleted.
- A manifest records the dataset hash, embedding model/backend and collection settings so the
  app can detect a missing or stale index and print the recovery command.
- `search()` passes the department/audience filter INTO the vector query (`where=`), so the
  top-k is chosen among eligible FAQs only (filter-then-rank, not rank-then-filter).
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from .config import Settings
from .dataset import dataset_hash, load_faqs
from .embeddings import Embedder
from .schemas import RetrievedFAQ

REBUILD_CMD = r".\.venv\Scripts\python.exe scripts\build_index.py"


class IndexNotReady(RuntimeError):
    """Raised when the vector index is missing or stale. Message includes the fix."""


def _client(settings: Settings):
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    settings.index_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(settings.index_dir), settings=ChromaSettings(anonymized_telemetry=False))


class FAQStore:
    def __init__(self, settings: Settings, embedder: Embedder):
        self.settings = settings
        self.embedder = embedder
        self._client = _client(settings)
        self._col = None
        self.last_where: dict | None = None  # observable record of the last filter sent

    # ------------------------------------------------------------------ build
    def build(self) -> dict:
        s = self.settings
        faqs = load_faqs(s.faq_dir)
        col = self._client.get_or_create_collection(name=s.collection_name, metadata={"hnsw:space": "cosine"})
        existing = set(col.get(include=[])["ids"])
        ids = [f.id for f in faqs]
        docs = [f.embedding_text() for f in faqs]
        t0 = time.perf_counter()
        vecs = self.embedder.embed(docs)
        embed_s = time.perf_counter() - t0
        metas = [
            {
                "faq_id": f.id,
                "department": f.department,
                "department_name": f.department_name,
                "audience": f.audience,
                "question": f.question,
                "answer": f.answer,
                "policy_ref": ",".join(f.policy_ref),
                "dataset_version": f.dataset_version,
            }
            for f in faqs
        ]
        col.upsert(ids=ids, embeddings=vecs, documents=docs, metadatas=metas)
        removed = sorted(existing - set(ids))
        if removed:
            col.delete(ids=removed)
        manifest = {
            "collection": s.collection_name,
            "distance": "cosine",
            "record_count": col.count(),
            "embedding_model": self.embedder.model_id,
            "embedding_backend": self.embedder.backend,
            "embedder_id": self.embedder.embedder_id,
            "embedding_dim": len(vecs[0]),
            "embedded_text": "Question: <question>\\nAnswer: <answer>",
            "metadata_fields": list(metas[0].keys()),
            "dataset_sha256": dataset_hash(s.faq_dir),
            "dataset_version": faqs[0].dataset_version,
            "built_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        s.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        self._col = col
        return {
            "upserted": len(ids),
            "new": len(set(ids) - existing),
            "updated": len(set(ids) & existing),
            "removed": removed,
            "count_after": col.count(),
            "embed_seconds": round(embed_s, 2),
            "manifest": manifest,
        }

    # ------------------------------------------------------------------ checks
    def check_ready(self) -> dict:
        s = self.settings
        if not s.manifest_path.exists():
            raise IndexNotReady(f"No vector index found. Build it with:  {REBUILD_CMD}")
        m = json.loads(s.manifest_path.read_text(encoding="utf-8"))
        problems = []
        if m.get("dataset_sha256") != dataset_hash(s.faq_dir):
            problems.append("FAQ data changed since the index was built")
        if m.get("embedder_id") != self.embedder.embedder_id:
            problems.append(f"index built with {m.get('embedder_id')} but app uses {self.embedder.embedder_id}")
        try:
            col = self._client.get_collection(s.collection_name)
            if col.count() != m.get("record_count"):
                problems.append("record count differs from manifest")
            self._col = col
        except Exception:
            problems.append("collection missing")
        if problems:
            raise IndexNotReady("Vector index is stale: " + "; ".join(problems) + f". Rebuild with:  {REBUILD_CMD}")
        return m

    @property
    def col(self):
        if self._col is None:
            self._col = self._client.get_collection(self.settings.collection_name)
        return self._col

    # ------------------------------------------------------------------ query
    @staticmethod
    def build_where(department: str, allowed_audiences: list[str]) -> dict:
        return {"$and": [{"department": {"$eq": department}}, {"audience": {"$in": list(allowed_audiences)}}]}

    def _to_results(self, res) -> list[RetrievedFAQ]:
        out = []
        for i, meta, dist in zip(res["ids"][0], res["metadatas"][0], res["distances"][0]):
            out.append(
                RetrievedFAQ(
                    id=i,
                    department=meta["department"],
                    audience=meta["audience"],
                    question=meta["question"],
                    answer=meta["answer"],
                    policy_ref=meta["policy_ref"],
                    similarity=round(1.0 - float(dist), 4),
                )
            )
        return out

    def search(self, query: str, department: str, allowed_audiences: list[str], k: int | None = None) -> list[RetrievedFAQ]:
        """Department-scoped retrieval: filter is applied inside the vector query."""
        k = k or self.settings.top_k
        where = self.build_where(department, allowed_audiences)
        self.last_where = where
        qv = self.embedder.embed([query])
        res = self.col.query(query_embeddings=qv, n_results=k, where=where, include=["metadatas", "distances"])
        return self._to_results(res)

    def search_global(self, query: str, k: int) -> list[RetrievedFAQ]:
        """Unfiltered retrieval (used only by the evaluation comparisons)."""
        self.last_where = None
        qv = self.embedder.embed([query])
        res = self.col.query(query_embeddings=qv, n_results=k, include=["metadatas", "distances"])
        return self._to_results(res)
