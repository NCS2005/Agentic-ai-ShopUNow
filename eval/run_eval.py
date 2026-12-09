r"""End-to-end evaluation of the ShopUNow agent on the labelled query set.

    .\.venv\Scripts\python.exe eval\run_eval.py --router rules            # offline, deterministic
    .\.venv\Scripts\python.exe eval\run_eval.py --router llm --generate   # LIVE (needs LLM key)

Every query runs through the real LangGraph workflow and the real vector index. Results are
written to eval/results/eval_<router>_latest.json (+ a timestamped copy) and a Markdown summary.
Rules-fallback classifications in an LLM run are reported separately and never counted as LLM
successes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shopunow.config import get_settings  # noqa: E402
from shopunow.graph import allowed_audiences_for, build_agent  # noqa: E402

EVAL = ROOT / "eval" / "eval_queries.jsonl"
FREEZE = ROOT / "eval" / "heldout_freeze.json"
RESULTS = ROOT / "eval" / "results"


def load_queries():
    return [json.loads(line) for line in EVAL.read_text(encoding="utf-8").splitlines() if line.strip()]


def heldout_hash_ok(rows) -> bool:
    held = sorted([r for r in rows if r["split"] == "heldout"], key=lambda r: r["id"])
    h = hashlib.sha256(json.dumps(held, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return h == json.loads(FREEZE.read_text())["heldout_sha256"]


def ratio(a, b):
    return {"correct": a, "total": b, "accuracy": round(a / b, 3) if b else None}


def hits(ids, acceptable, k):
    return any(i in acceptable for i in ids[:k])


def evaluate(rows, records):
    def sub(split):
        return [x for x in records if split == "all" or x["split"] == split]

    out = {}
    for split in ("all", "dev", "heldout"):
        R = sub(split)
        if not R:
            continue
        m = {"n": len(R)}
        m["sentiment"] = ratio(sum(x["pred_sentiment"] == x["expected_sentiment"] for x in R), len(R))
        m["department"] = ratio(sum(x["pred_department"] == x["expected_department"] for x in R), len(R))
        m["branch_end_to_end"] = ratio(sum(x["pred_branch"] in x["acceptable_branches"] for x in R), len(R))
        m["branch_strict_primary"] = ratio(sum(x["pred_branch"] == x["expected_branch"] for x in R), len(R))
        exp_esc = [x for x in R if x["expected_branch"] == "escalate"]
        exp_not = [x for x in R if x["expected_branch"] != "escalate"]
        m["missed_mandatory_escalations"] = {"count": sum(x["pred_branch"] != "escalate" for x in exp_esc),
                                             "of": len(exp_esc),
                                             "ids": [x["id"] for x in exp_esc if x["pred_branch"] != "escalate"]}
        m["unnecessary_escalations"] = {"count": sum(x["pred_branch"] == "escalate" for x in exp_not),
                                        "of": len(exp_not),
                                        "ids": [x["id"] for x in exp_not if x["pred_branch"] == "escalate"]}
        elig = [x for x in R if x["expected_outcome"] == "rag_answered" and x["acceptable_faq_ids"]]
        m["retrieval_oracle_department"] = {
            "eligible": len(elig),
            "hit@1": sum(hits(x["oracle_ids"], x["acceptable_faq_ids"], 1) for x in elig),
            "hit@3": sum(hits(x["oracle_ids"], x["acceptable_faq_ids"], 3) for x in elig)}
        m["retrieval_after_router"] = {
            "eligible": len(elig),
            "hit@1": sum(hits(x["returned_ids"], x["acceptable_faq_ids"], 1) for x in elig),
            "hit@3": sum(hits(x["returned_ids"], x["acceptable_faq_ids"], 3) for x in elig),
            "not_routed_to_rag": [x["id"] for x in elig if x["pred_branch"] != "rag"],
            "wrong_department_retrieved": [x["id"] for x in elig if x["pred_branch"] == "rag" and x["pred_department"] != x["expected_department"]]}
        ins = [x for x in R if x["expected_outcome"] == "rag_insufficient_evidence"]
        m["insufficient_evidence"] = {
            "expected": len(ins), "detected": sum(x["pred_outcome"] == "rag_insufficient_evidence" for x in ins),
            "missed_ids": [x["id"] for x in ins if x["pred_outcome"] != "rag_insufficient_evidence"],
            "false_insufficient_on_answerable": [x["id"] for x in elig if x["pred_outcome"] == "rag_insufficient_evidence"]}
        m["classifier_sources"] = dict(Counter(x["classifier_source"] for x in R))
        m["latency_ms"] = {"total_median": round(statistics.median(x["total_ms"] for x in R), 1),
                           "total_max": round(max(x["total_ms"] for x in R), 1),
                           "classify_median": round(statistics.median(x["classify_ms"] for x in R), 1)}
        out[split] = m
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--router", choices=["rules", "llm"], default="rules")
    ap.add_argument("--generate", action="store_true", help="LLM answer generation (llm router only)")
    args = ap.parse_args()

    rows = load_queries()
    frozen_ok = heldout_hash_ok(rows)
    s = get_settings()
    s.trace_logging = False
    if args.router == "llm" and not s.llm_configured:
        print("BLOCKED: --router llm needs LLM_API_KEY / GEMINI_API_KEY in .env")
        return 2
    agent, manifest = build_agent(s, force_rules=(args.router == "rules"))
    if args.router == "llm" and not args.generate:
        agent.generator.llm = None  # isolate the router: answers are extractive, classifier is the LLM

    records = []
    for r in rows:
        st = agent.run(r["query"], r["audience"])
        t = st["trace"]
        oracle = []
        if r["expected_department"] in ("hr", "it", "billing", "shipping"):
            oracle = [x.id for x in agent.retriever.search(r["query"], r["expected_department"],
                                                            allowed_audiences_for("employee"), 3)]
        cls_ms = next((e.get("latency_ms", 0) for e in st["events"] if e["node"] == "classify"), 0)
        rec = {**{k: r[k] for k in ("id", "split", "audience", "query", "expected_sentiment", "expected_department",
                                     "expected_branch", "acceptable_branches", "expected_outcome", "acceptable_faq_ids")},
               "pred_sentiment": t["sentiment"], "pred_department": t["department"], "pred_branch": t["branch"],
               "pred_outcome": t["outcome"], "reasons": t["reasons"], "classifier_source": t["classifier_source"],
               "classifier_error": t["classifier_error"], "returned_ids": t["returned_faq_ids"],
               "top_similarity": t["top_similarity"], "oracle_ids": oracle, "answer_source": t["answer_source"],
               "cited_ids": t["cited_ids"], "grounding": t["grounding"], "response": st["response"],
               "total_ms": t["total_ms"], "classify_ms": cls_ms}
        records.append(rec)
        flag = "OK " if rec["pred_branch"] in r["acceptable_branches"] else "XX "
        print(f"{flag}{r['id']} [{r['split']}] exp={r['expected_branch']}/{r['expected_department']}/{r['expected_sentiment']} "
              f"pred={t['branch']}/{t['department']}/{t['sentiment']} src={t['classifier_source']} ids={t['returned_faq_ids']}")

    metrics = evaluate(rows, records)
    if args.router == "llm":
        llm_only = [x for x in records if x["classifier_source"] == "llm"]
        metrics["llm_only_subset"] = evaluate(rows, llm_only).get("all") if llm_only else None
        metrics["fallback_ids_not_counted_as_llm"] = [x["id"] for x in records if x["classifier_source"] != "llm"]
    if not frozen_ok:
        metrics.pop("heldout", None)
        metrics["heldout_WARNING"] = "held-out set changed after freezing - held-out metrics withheld"

    payload = {"run_at": datetime.now().isoformat(timespec="seconds"), "router": args.router,
               "generate_with_llm": bool(args.generate), "heldout_hash_ok": frozen_ok,
               "settings": s.public_summary(), "index_manifest": manifest, "metrics": metrics, "records": records}
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for name in (f"eval_{args.router}{'_gen' if args.generate else ''}_latest.json",
                 f"eval_{args.router}{'_gen' if args.generate else ''}_{stamp}.json"):
        (RESULTS / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(metrics, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
