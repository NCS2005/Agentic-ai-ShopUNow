"""Embedding backends for all-MiniLM-L6-v2 (384-d, L2-normalised sentence vectors)."""
from __future__ import annotations

from .config import Settings

MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"


class OnnxMiniLM:
    """Default: Chroma's bundled ONNX runtime for all-MiniLM-L6-v2 (CPU, no PyTorch).

    First use downloads ~80 MB to ~/.cache/chroma/onnx_models/ and verifies its SHA-256.
    """

    backend = "onnx"

    def __init__(self):
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

        self._ef = ONNXMiniLM_L6_V2(preferred_providers=["CPUExecutionProvider"])

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [list(map(float, v)) for v in self._ef(texts)]


class NumpyMiniLM:
    backend = "numpy"

    def __init__(self, model_dir: str):
        from .minilm_numpy import MiniLMNumpy

        if not model_dir:
            raise RuntimeError("EMBEDDING_BACKEND=numpy needs MINILM_DIR pointing at the model folder")
        self._m = MiniLMNumpy(model_dir)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._m.embed(texts)


class Embedder:
    def __init__(self, impl):
        self._impl = impl
        self.backend = impl.backend
        self.model_id = MODEL_ID

    @property
    def embedder_id(self) -> str:
        return f"{self.model_id}|{self.backend}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._impl.embed(texts)


_CACHE: dict[str, Embedder] = {}


def get_embedder(settings: Settings) -> Embedder:
    key = f"{settings.embedding_backend}|{settings.minilm_dir}"
    if key not in _CACHE:
        if settings.embedding_backend == "numpy":
            _CACHE[key] = Embedder(NumpyMiniLM(settings.minilm_dir))
        elif settings.embedding_backend == "onnx":
            _CACHE[key] = Embedder(OnnxMiniLM())
        else:
            raise ValueError(f"Unknown EMBEDDING_BACKEND {settings.embedding_backend!r} (use onnx or numpy)")
    return _CACHE[key]
