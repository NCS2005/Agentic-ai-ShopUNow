r"""Controlled comparisons that defend specific design choices. Same inputs, one variable changed.

    .\.venv\Scripts\python.exe eval\run_comparisons.py

C1 retrieval scope : filter-then-rank (chosen) vs global top-3 then filter vs global top-3 unfiltered
C2 depth          : top-1 vs top-3 hit rate with the gold department
C3 router         : keyword rules vs structured LLM (needs eval_llm_latest.json from a live run)
C4 representation : embed question+answer (chosen) vs question only
Eligible items = queries whose expected outcome is an answer from a known FAQ (acceptable_faq_ids).
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shopunow.config import get_settings  # noqa: E402
from shopunow.dataset import load_faqs  # noqa: E402
from shopunow.embeddings import get_embedder  # noqa: E402
from shopunow.graph import allowed_audiences_for  # noqa: E402
from shopunow.vectorstore import FAQStore  # noqa: E402

RES = ROOT / "eval" / "results"
rows = [json.loads(x) for x in (ROOT / "eval" / "eval_queries.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
elig = [r for r in rows if r["expected_outcome"] == "rag_answered" and r["acceptable_faq_ids"]]
s = get_settings()
emb = get_embedder(s)
store = FAQStore(s, emb)
store.check_ready()
faqs = {f.id: f for f in load_faqs(s.faq_dir)}
out = {"embedder": emb.embedder_id, "eligible_n": len(elig), "eligible_ids": [r["id"] for r in elig]}

# ---------------------------------------------------------------- C1 + C2
c1 = {"filtered_hit@3": 0, "postfilter_hit@3": 0, "global_hit@3": 0, "postfilter_short_lists": 0,
      "global_wrong_department_results": 0, "customer_queries": 0, "customer_global_results_from_employee_faqs": 0,
      "examples_order_matters": []}
c2 = {"top1_hit": 0, "top3_hit": 0, "rescued_by_top3": []}
for r in elig:
    acc, dept = r["acceptable_faq_ids"], r["expected_department"]
    pre = [x.id for x in store.search(r["query"], dept, allowed_audiences_for(r["audience"]), 3)]
    glob = store.search_global(r["query"], 3)
    post = [x.id for x in glob if x.department == dept]
    c1["filtered_hit@3"] += any(i in acc for i in pre)
    c1["postfilter_hit@3"] += any(i in acc for i in post)
    c1["global_hit@3"] += any(x.id in acc for x in glob)
    c1["postfilter_short_lists"] += len(post) < 3
    c1["global_wrong_department_results"] += sum(x.department != dept for x in glob)
    if r["audience"] == "customer":
        c1["customer_queries"] += 1
        c1["customer_global_results_from_employee_faqs"] += sum(x.audience == "employee" for x in glob)
    if any(i in acc for i in pre) and not any(i in acc for i in post):
        c1["examples_order_matters"].append({"id": r["id"], "query": r["query"], "filtered_top3": pre,
                                             "global_top3": [(x.id, x.department, x.similarity) for x in glob]})
    c2["top1_hit"] += pre[0] in acc
    c2["top3_hit"] += any(i in acc for i in pre)
    if pre[0] not in acc and any(i in acc for i in pre):
        c2["rescued_by_top3"].append({"id": r["id"], "top3": pre, "acceptable": acc})
# Show at least one concrete order-matters case even if no eligible item flips: the walkthrough query.
if not c1["examples_order_matters"]:
    probe = "Someone asked for my password and a one-time code by email, is that you?"
    c1["probe_example"] = {"query": probe, "audience": "customer",
                           "filtered_billing_top3": [x.id for x in store.search(probe, "billing", ["customer"], 3)],
                           "global_top3": [(x.id, x.department, x.audience, x.similarity) for x in store.search_global(probe, 3)]}
out["C1_retrieval_scope"] = c1
out["C2_top1_vs_top3"] = c2

# ---------------------------------------------------------------- C3
c3 = {}
for router in ("rules", "llm"):
    cands = [RES / f"eval_{router}_latest.json", RES / f"eval_{router}_gen_latest.json"]
    p = next((c for c in cands if c.exists()), None)
    if p:
        d = json.loads(p.read_text(encoding="utf-8"))
        c3[router] = {"run_at": d["run_at"], "metrics_heldout": d["metrics"].get("heldout"), "metrics_all": d["metrics"]["all"],
                      "by_id": {x["id"]: (x["pred_branch"], x["pred_department"], x["pred_sentiment"], x["classifier_source"]) for x in d["records"]}}
if "rules" in c3 and "llm" in c3:
    c3["disagreements"] = [{"id": i, "rules": c3["rules"]["by_id"][i], "llm": c3["llm"]["by_id"][i]}
                           for i in c3["rules"]["by_id"] if c3["rules"]["by_id"][i][:3] != c3["llm"]["by_id"][i][:3]]
else:
    c3["status"] = "LLM run not available yet - run: eval\\run_eval.py --router llm"
for k in ("rules", "llm"):
    if k in c3:
        c3[k].pop("by_id")
out["C3_router"] = c3

# ---------------------------------------------------------------- C4
ids = list(faqs)
qa = np.array(emb.embed([faqs[i].embedding_text() for i in ids]))
qo = np.array(emb.embed([faqs[i].question for i in ids]))
c4 = {"question_answer_hit@1": 0, "question_only_hit@1": 0, "question_answer_hit@3": 0, "question_only_hit@3": 0, "flips": []}
for r in elig:
    qv = np.array(emb.embed([r["query"]])[0])
    mask = np.array([faqs[i].department == r["expected_department"] for i in ids])
    ranks = {}
    for name, M in (("question_answer", qa), ("question_only", qo)):
        sims = np.where(mask, M @ qv, -9)
        order = [ids[j] for j in np.argsort(-sims)[:3]]
        ranks[name] = order
        c4[f"{name}_hit@1"] += order[0] in r["acceptable_faq_ids"]
        c4[f"{name}_hit@3"] += any(i in r["acceptable_faq_ids"] for i in order)
    if (ranks["question_answer"][0] in r["acceptable_faq_ids"]) != (ranks["question_only"][0] in r["acceptable_faq_ids"]):
        c4["flips"].append({"id": r["id"], "query": r["query"], **ranks, "acceptable": r["acceptable_faq_ids"]})
out["C4_embedded_text"] = c4

(RES / "comparisons_latest.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, indent=1, ensure_ascii=False)[:6000])
