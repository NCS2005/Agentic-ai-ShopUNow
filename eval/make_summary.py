r"""Turn the latest result JSON files into eval/results/SUMMARY.md (tables used by the report).
    .\.venv\Scripts\python.exe eval\make_summary.py
"""
import json
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"


def load(name):
    p = RES / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def frac(d):
    return f"{d['correct']}/{d['total']} ({d['accuracy']:.0%})" if d and d["total"] else "-"


def block(title, d):
    if not d:
        return [f"### {title}", "", "*Not run yet - see the live commands in the README.*", ""]
    L = [f"### {title}", "", f"Run at {d['run_at']} · classifier sources: " +
         ", ".join(f"{k}={v}" for k, v in d['metrics']['all']['classifier_sources'].items()) +
         f" · embedder `{d['index_manifest']['embedder_id']}` · held-out hash ok: {d['heldout_hash_ok']}", "",
         "| metric | held-out (n=30) | dev (n=14) | all (n=44) |", "|---|---|---|---|"]
    m = d["metrics"]
    def row(label, f):
        L.append(f"| {label} | " + " | ".join(f(m[s]) if s in m else "-" for s in ("heldout", "dev", "all")) + " |")
    row("Sentiment accuracy", lambda x: frac(x["sentiment"]))
    row("Department accuracy", lambda x: frac(x["department"]))
    row("End-to-end branch accuracy", lambda x: frac(x["branch_end_to_end"]))
    row("Missed mandatory escalations", lambda x: f"{x['missed_mandatory_escalations']['count']}/{x['missed_mandatory_escalations']['of']} {x['missed_mandatory_escalations']['ids']}")
    row("Unnecessary escalations", lambda x: f"{x['unnecessary_escalations']['count']}/{x['unnecessary_escalations']['of']} {x['unnecessary_escalations']['ids']}")
    row("Retrieval Hit@1 / Hit@3, gold dept", lambda x: f"{x['retrieval_oracle_department']['hit@1']} / {x['retrieval_oracle_department']['hit@3']} of {x['retrieval_oracle_department']['eligible']}")
    row("Retrieval Hit@1 / Hit@3, after router", lambda x: f"{x['retrieval_after_router']['hit@1']} / {x['retrieval_after_router']['hit@3']} of {x['retrieval_after_router']['eligible']}")
    row("Insufficient evidence detected", lambda x: f"{x['insufficient_evidence']['detected']}/{x['insufficient_evidence']['expected']} missed {x['insufficient_evidence']['missed_ids']}")
    row("Median / max latency (ms)", lambda x: f"{x['latency_ms']['total_median']} / {x['latency_ms']['total_max']}")
    return L + [""]


L = ["# Evaluation summary (generated)", "",
     "Hit@k = at least one acceptable FAQ ID among the top-k returned. 'Gold dept' retrieval uses the labelled department "
     "(isolates the retriever); 'after router' uses whatever the classifier predicted (end-to-end). Branch accuracy counts "
     "a prediction correct if it is in the item's acceptable branches (3 ambiguous items accept clarify or rag).", ""]
L += block("Keyword rules router (offline, deterministic)", load("eval_rules_latest.json"))
L += block("Structured LLM router (live)", load("eval_llm_latest.json") or load("eval_llm_gen_latest.json"))
c = load("comparisons_latest.json")
if c:
    c1, c2, c4 = c["C1_retrieval_scope"], c["C2_top1_vs_top3"], c["C4_embedded_text"]
    n = c["eligible_n"]
    L += ["## Controlled comparisons (gold department, all 24 eligible queries)", "",
          "| comparison | variant | result |", "|---|---|---|",
          f"| C1 scope | filter inside query (chosen) | Hit@3 {c1['filtered_hit@3']}/{n}; always 3 results |",
          f"| C1 scope | global top-3, then drop other depts | Hit@3 {c1['postfilter_hit@3']}/{n}; fewer than 3 results left in {c1['postfilter_short_lists']}/{n} queries |",
          f"| C1 scope | global top-3, no filter | Hit@3 {c1['global_hit@3']}/{n}; {c1['global_wrong_department_results']} wrong-department results; {c1['customer_global_results_from_employee_faqs']} employee-only FAQs shown to {c1['customer_queries']} customer queries |",
          f"| C2 depth | top-1 | Hit {c2['top1_hit']}/{n} |",
          f"| C2 depth | top-3 | Hit {c2['top3_hit']}/{n} (rescued: {', '.join(x['id'] for x in c2['rescued_by_top3'])}) |",
          f"| C4 embedded text | question + answer (chosen) | Hit@1 {c4['question_answer_hit@1']}/{n}, Hit@3 {c4['question_answer_hit@3']}/{n} |",
          f"| C4 embedded text | question only | Hit@1 {c4['question_only_hit@1']}/{n}, Hit@3 {c4['question_only_hit@3']}/{n} |", ""]
    if "disagreements" in c["C3_router"]:
        L += ["### C3 router disagreements (rules vs LLM): branch / department / sentiment / source", ""]
        for d in c["C3_router"]["disagreements"]:
            L.append(f"- {d['id']}: rules {d['rules']} vs LLM {d['llm']}")
        L.append("")
    else:
        L += ["C3 (keyword vs LLM router): " + c["C3_router"].get("status", ""), ""]
t = load("threshold_tuning.json")
if t:
    L += [f"Evidence-gate threshold MIN_SIMILARITY = {t['chosen_min_similarity']} chosen on the dev split only "
          f"({t['best_correct']}/{t['n']} dev points separated; tied range {t['tied_threshold_range']}). {t['caveat']}", ""]
(RES / "SUMMARY.md").write_text("\n".join(L), encoding="utf-8")
print("\n".join(L))
