r"""Choose MIN_SIMILARITY (evidence gate) using the DEV split only.

    .\.venv\Scripts\python.exe eval\tune_threshold.py

For each dev query that should reach RAG, retrieve with the GOLD department and record the top-1
cosine similarity. Answerable queries should sit above the threshold, 'insufficient evidence'
queries below it. The threshold is the midpoint of the widest gap that best separates the two
groups. Held-out queries are never read here.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shopunow.config import get_settings  # noqa: E402
from shopunow.embeddings import get_embedder  # noqa: E402
from shopunow.graph import allowed_audiences_for  # noqa: E402
from shopunow.vectorstore import FAQStore  # noqa: E402

rows = [json.loads(x) for x in (ROOT / "eval" / "eval_queries.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
dev = [r for r in rows if r["split"] == "dev" and r["expected_outcome"] in ("rag_answered", "rag_insufficient_evidence")]
s = get_settings()
store = FAQStore(s, get_embedder(s))
store.check_ready()
pts = []
for r in dev:
    top = store.search(r["query"], r["expected_department"], allowed_audiences_for(r["audience"]), 1)[0]
    pts.append({"id": r["id"], "label": r["expected_outcome"], "top_id": top.id, "top_similarity": top.similarity})

best = None
for t100 in range(20, 81):
    t = t100 / 100
    correct = sum((p["top_similarity"] >= t) == (p["label"] == "rag_answered") for p in pts)
    if best is None or correct > best[1]:
        best = (t, correct, [t])
    elif correct == best[1]:
        best[2].append(t)
lo, hi = min(best[2]), max(best[2])
chosen = round((lo + hi) / 2, 2)
result = {"split_used": "dev", "n": len(pts), "points": sorted(pts, key=lambda p: p["top_similarity"]),
          "best_correct": best[1], "tied_threshold_range": [lo, hi], "chosen_min_similarity": chosen,
          "embedder": get_embedder(s).embedder_id,
          "caveat": "Only %d dev 'insufficient evidence' examples - this threshold is a weak, small-sample choice; "
                    "the LLM generator's own 'insufficient' judgement is the second line of defence."
                    % sum(p["label"] != "rag_answered" for p in pts)}
out = ROOT / "eval" / "results" / "threshold_tuning.json"
out.write_text(json.dumps(result, indent=2), encoding="utf-8")
for p in result["points"]:
    print(f"{p['top_similarity']:.4f}  {p['label']:<26} {p['id']} top={p['top_id']}")
print(f"best={best[1]}/{len(pts)} range={lo}-{hi} chosen MIN_SIMILARITY={chosen}")
