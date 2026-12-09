r"""Compare the default ONNX embedder with the reference NumPy implementation of the same
all-MiniLM-L6-v2 weights. Needs the ONNX model (auto-downloads) and MINILM_DIR pointing at a
folder containing model.safetensors + tokenizer.json from sentence-transformers/all-MiniLM-L6-v2.
    $env:MINILM_DIR="C:\path\to\all-MiniLM-L6-v2"; .\.venv\Scripts\python.exe scripts\check_embedder_parity.py
Success: every cosine similarity >= 0.9999.
"""
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shopunow.embeddings import NumpyMiniLM, OnnxMiniLM  # noqa: E402

TEXTS = ["How long does a refund take to reach my UPI account?", "Where can I download my payslip?",
         "Question: How can I track my order?\nAnswer: A tracking link is sent by email and SMS when your order ships."]
a = np.array(OnnxMiniLM().embed(TEXTS))
b = np.array(NumpyMiniLM(os.environ.get("MINILM_DIR", "")).embed(TEXTS))
cos = (a * b).sum(1) / (np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1))
for t, c in zip(TEXTS, cos):
    print(f"{c:.6f}  {t[:60]}")
print("PARITY OK" if (cos >= 0.9999).all() else "PARITY MISMATCH")
