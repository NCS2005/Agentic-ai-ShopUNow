r"""Validate the FAQ dataset, then (re)build the persistent Chroma index.

Usage (Windows PowerShell, from the project folder):
    .\.venv\Scripts\python.exe scripts\build_index.py
Safe to run repeatedly: records are upserted by stable FAQ ID, so duplicates never accumulate.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shopunow.config import get_settings  # noqa: E402
from shopunow.dataset import validate_dataset  # noqa: E402
from shopunow.embeddings import get_embedder  # noqa: E402
from shopunow.vectorstore import FAQStore  # noqa: E402


def main() -> int:
    s = get_settings()
    report = validate_dataset(s.faq_dir, s.policy_sheet)
    if not report["ok"]:
        print("Dataset validation FAILED - index not built:")
        for e in report["errors"]:
            print("  -", e)
        return 1
    print(f"Dataset OK: {report['total_faqs']} FAQs {report['per_department']}")
    emb = get_embedder(s)
    print(f"Embedding with {emb.embedder_id} ...")
    stats = FAQStore(s, emb).build()
    print(json.dumps({k: v for k, v in stats.items() if k != "manifest"}, indent=2))
    print(f"Manifest written to {s.manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
