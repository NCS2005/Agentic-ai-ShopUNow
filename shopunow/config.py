"""Central configuration. Values come from environment variables or a local `.env` file.

Secrets (the LLM API key) are only ever read from the environment; they are never
written to logs, traces, manifests or documents.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

try:  # optional: python-dotenv
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=False)
except Exception:  # pragma: no cover - dotenv missing is fine
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass
class Settings:
    # ---- data & index -------------------------------------------------
    faq_dir: Path = PROJECT_ROOT / "data" / "faqs"
    policy_sheet: Path = PROJECT_ROOT / "data" / "policy_sheet.md"
    index_dir: Path = PROJECT_ROOT / "index" / "chroma"
    manifest_path: Path = PROJECT_ROOT / "index" / "manifest.json"
    collection_name: str = "shopunow_faqs"

    # ---- embeddings ---------------------------------------------------
    # "onnx"  = Chroma's ONNX export of all-MiniLM-L6-v2 (default, CPU, auto-download ~80 MB)
    # "numpy" = reference NumPy implementation of the same weights (needs MINILM_DIR)
    embedding_backend: str = field(default_factory=lambda: _env("EMBEDDING_BACKEND", "onnx"))
    minilm_dir: str = field(default_factory=lambda: _env("MINILM_DIR", ""))

    # ---- retrieval ------------------------------------------------------
    top_k: int = field(default_factory=lambda: int(_env("TOP_K", "3")))
    # Cosine similarity below which the top FAQ is treated as "not evidence".
    # Tuned on the DEV split only (eval/results/threshold_tuning.json).
    min_similarity: float = field(default_factory=lambda: float(_env("MIN_SIMILARITY", "0.34")))

    # ---- LLM (one OpenAI-compatible provider; Gemini by default) --------
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "gemini"))
    llm_base_url: str = field(
        default_factory=lambda: _env("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
    )
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "gemini-3.8-flash"))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY") or _env("GEMINI_API_KEY"))
    llm_timeout_s: float = field(default_factory=lambda: float(_env("LLM_TIMEOUT_S", "25")))
    llm_reasoning_effort: str = field(default_factory=lambda: _env("LLM_REASONING_EFFORT", "low"))

    # "auto" = LLM if a key is configured, else rules. "rules" = force offline rules classifier.
    classifier_mode: str = field(default_factory=lambda: _env("CLASSIFIER_MODE", "auto"))

    # ---- diagnostics ----------------------------------------------------
    trace_log: Path = PROJECT_ROOT / "runtime" / "traces.jsonl"
    trace_logging: bool = field(default_factory=lambda: _env("TRACE_LOGGING", "1") == "1")

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key)

    def public_summary(self) -> dict:
        """Settings that are safe to display (never includes the API key)."""
        return {
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
            "llm_key_present": self.llm_configured,
            "classifier_mode": self.classifier_mode,
            "embedding_backend": self.embedding_backend,
            "top_k": self.top_k,
            "min_similarity": self.min_similarity,
        }


def get_settings() -> Settings:
    return Settings()
