"""Shared offline fixtures. No network, no API key and no model download needed."""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shopunow.config import Settings  # noqa: E402
from shopunow.schemas import Classification  # noqa: E402
from shopunow.vectorstore import FAQStore  # noqa: E402


class HashEmbedder:
    """Deterministic bag-of-words hashing embedder: lets tests exercise the REAL Chroma store
    (filters, upserts, manifests) without downloading the neural model."""

    backend = "test-hash"
    model_id = "test/hash-bow-384"

    @property
    def embedder_id(self):
        return f"{self.model_id}|{self.backend}"

    def embed(self, texts):
        out = []
        for t in texts:
            v = np.zeros(384)
            for tok in re.findall(r"[a-z0-9]+", t.lower()):
                v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % 384] += 1.0
            n = np.linalg.norm(v) or 1.0
            out.append((v / n).tolist())
        return out


@pytest.fixture
def tmp_settings(tmp_path) -> Settings:
    faq_dir = tmp_path / "faqs"
    shutil.copytree(ROOT / "data" / "faqs", faq_dir)
    s = Settings()
    s.faq_dir = faq_dir
    s.policy_sheet = ROOT / "data" / "policy_sheet.md"
    s.index_dir = tmp_path / "chroma"
    s.manifest_path = tmp_path / "manifest.json"
    s.trace_log = tmp_path / "traces.jsonl"
    s.llm_api_key = ""
    return s


@pytest.fixture
def built_store(tmp_settings) -> FAQStore:
    store = FAQStore(tmp_settings, HashEmbedder())
    store.build()
    return store


class SpyRetriever:
    """Wraps a real store and records every call, so tests can prove what was (or wasn't) sent."""

    def __init__(self, store):
        self.store = store
        self.calls = []
        self.last_where = None

    def search(self, query, department, allowed_audiences, k):
        res = self.store.search(query, department, allowed_audiences, k)
        self.last_where = self.store.last_where
        self.calls.append({"query": query, "department": department, "audiences": list(allowed_audiences),
                           "k": k, "where": self.last_where, "result_departments": [r.department for r in res]})
        return res


class FixedClassifier:
    """Stands in for the LLM: returns a predetermined Classification (deterministic tests)."""

    source = "llm"
    model = "fixed-test-classifier"

    def __init__(self, sentiment, department, **kw):
        self.c = Classification(sentiment=sentiment, department=department, **kw)
        self.calls = 0

    def classify(self, query, audience):
        self.calls += 1
        return self.c


class RaisingClassifier:
    source = "llm"
    model = "broken"

    def classify(self, query, audience):
        from shopunow.llm import LLMError

        raise LLMError("provider unreachable: APIConnectionError")
