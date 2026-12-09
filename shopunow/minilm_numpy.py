"""Reference NumPy implementation of sentence-transformers/all-MiniLM-L6-v2.

WHY THIS FILE EXISTS
--------------------
The application's default embedder is Chroma's ONNX export of all-MiniLM-L6-v2
(see shopunow/embeddings.py). The build sandbox used to prepare this project
could not download that ONNX file, so the published evaluation numbers were
computed with this small NumPy re-implementation of the *same* weights
(model.safetensors, SHA-256 53aa5117...d9db, identical to the Hugging Face file).

It is a fallback/reference backend, not the normal runtime path. Run
`python scripts/check_embedder_parity.py` on a machine that has both backends to
confirm that they agree (cosine similarity ~1.0 between the two vectors).

Pipeline (same as sentence-transformers): WordPiece tokens -> 6-layer BERT
encoder -> mean pooling over real tokens -> L2 normalisation -> 384-d vector.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

_DTYPES = {"F32": np.float32, "F16": np.float16, "I64": np.int64}


def load_safetensors(path: Path) -> dict[str, np.ndarray]:
    """Minimal safetensors reader (8-byte header length, JSON header, raw tensors)."""
    raw = Path(path).read_bytes()
    (header_len,) = struct.unpack("<Q", raw[:8])
    header = json.loads(raw[8 : 8 + header_len])
    base = 8 + header_len
    tensors = {}
    for name, meta in header.items():
        if name == "__metadata__":
            continue
        start, end = meta["data_offsets"]
        arr = np.frombuffer(raw[base + start : base + end], dtype=_DTYPES[meta["dtype"]])
        tensors[name] = arr.reshape(meta["shape"]).astype(np.float32)
    return tensors


def _layer_norm(x, w, b, eps=1e-12):
    mu = x.mean(-1, keepdims=True)
    var = ((x - mu) ** 2).mean(-1, keepdims=True)
    return (x - mu) / np.sqrt(var + eps) * w + b


_erf = np.vectorize(math.erf, otypes=[np.float32])


def _gelu(x):
    return 0.5 * x * (1.0 + _erf(x / math.sqrt(2.0)))


class MiniLMNumpy:
    MODEL_ID = "sentence-transformers/all-MiniLM-L6-v2"

    def __init__(self, model_dir: str | Path, max_len: int = 256):
        from tokenizers import Tokenizer  # installed with chromadb

        model_dir = Path(model_dir)
        self.tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.tok.enable_truncation(max_length=max_len)
        self.tok.no_padding()
        t = load_safetensors(model_dir / "model.safetensors")
        # Some exports prefix keys with "bert." - normalise.
        self.w = {k[5:] if k.startswith("bert.") else k: v for k, v in t.items()}
        self.n_layers = 6
        self.n_heads = 12
        self.dim = 384

    def _encode_one(self, text: str) -> np.ndarray:
        enc = self.tok.encode(text)
        ids = np.array(enc.ids)
        w = self.w
        x = (
            w["embeddings.word_embeddings.weight"][ids]
            + w["embeddings.position_embeddings.weight"][: len(ids)]
            + w["embeddings.token_type_embeddings.weight"][0]
        )
        x = _layer_norm(x, w["embeddings.LayerNorm.weight"], w["embeddings.LayerNorm.bias"])
        hd = self.dim // self.n_heads
        for i in range(self.n_layers):
            p = f"encoder.layer.{i}."
            q = x @ w[p + "attention.self.query.weight"].T + w[p + "attention.self.query.bias"]
            k = x @ w[p + "attention.self.key.weight"].T + w[p + "attention.self.key.bias"]
            v = x @ w[p + "attention.self.value.weight"].T + w[p + "attention.self.value.bias"]
            L = x.shape[0]
            q = q.reshape(L, self.n_heads, hd).transpose(1, 0, 2)
            k = k.reshape(L, self.n_heads, hd).transpose(1, 0, 2)
            v = v.reshape(L, self.n_heads, hd).transpose(1, 0, 2)
            scores = q @ k.transpose(0, 2, 1) / math.sqrt(hd)
            scores = scores - scores.max(-1, keepdims=True)
            probs = np.exp(scores)
            probs /= probs.sum(-1, keepdims=True)
            ctx = (probs @ v).transpose(1, 0, 2).reshape(L, self.dim)
            attn = ctx @ w[p + "attention.output.dense.weight"].T + w[p + "attention.output.dense.bias"]
            x = _layer_norm(x + attn, w[p + "attention.output.LayerNorm.weight"], w[p + "attention.output.LayerNorm.bias"])
            h = _gelu(x @ w[p + "intermediate.dense.weight"].T + w[p + "intermediate.dense.bias"])
            h = h @ w[p + "output.dense.weight"].T + w[p + "output.dense.bias"]
            x = _layer_norm(x + h, w[p + "output.LayerNorm.weight"], w[p + "output.LayerNorm.bias"])
        pooled = x.mean(0)  # single sequence, no padding -> plain mean
        return pooled / np.linalg.norm(pooled)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_one(t).tolist() for t in texts]
