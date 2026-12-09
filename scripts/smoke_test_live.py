r"""LIVE smoke test: real LLM classification + real retrieval + real answer generation.

Needs LLM_API_KEY (or GEMINI_API_KEY) in .env and a built index. Run:
    .\.venv\Scripts\python.exe scripts\smoke_test_live.py
Success evidence: every line says PASS, classifier_source is "llm" (not rules_fallback),
answer_source is "llm", and a JSON record is written to eval\results\live_smoke_*.json.
The API key is never printed or saved.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shopunow.config import get_settings  # noqa: E402
from shopunow.graph import build_agent  # noqa: E402

CASES = [
    ("customer", "How long does a refund take to reach my UPI account?",
     dict(branch="rag", department="billing", answer_source="llm")),
    ("customer", "I'm furious - my refund still hasn't reached my UPI account!",
     dict(branch="escalate", retrieval_calls=0)),
    ("customer", "Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks!",
     dict(branch="escalate", department="unsupported", retrieval_calls=0)),
    ("employee", "Where can I download my payslip?", dict(branch="rag", department="hr", answer_source="llm")),
]


def main() -> int:
    s = get_settings()
    if not s.llm_configured:
        print("BLOCKED: no LLM key. Add LLM_API_KEY=... (or GEMINI_API_KEY=...) to .env, then rerun.")
        return 2
    agent, manifest = build_agent(s)
    print(f"Provider={s.llm_provider} model={s.llm_model} embedder={manifest['embedder_id']}")
    records, ok = [], True
    for audience, q, exp in CASES:
        st = agent.run(q, audience)
        t = st["trace"]
        checks = {"classifier_source": t["classifier_source"] == "llm"}
        for k, v in exp.items():
            checks[k] = t.get(k) == v
        if exp.get("branch") == "rag":
            checks["grounding"] = t["grounding"] == "pass"
        passed = all(checks.values())
        ok &= passed
        print(f"{'PASS' if passed else 'FAIL'} [{audience}] {q}")
        print(f"     source={t['classifier_source']} sentiment={t['sentiment']} dept={t['department']} branch={t['branch']} "
              f"retrieval_calls={t['retrieval_calls']} faq_ids={t['returned_faq_ids']} cited={t['cited_ids']} "
              f"answer_source={t['answer_source']} grounding={t['grounding']} total_ms={t['total_ms']}")
        if t.get("classifier_error"):
            print(f"     classifier_error={t['classifier_error']}")
        print(f"     response: {st['response'][:220]}")
        records.append({"audience": audience, "query": q, "expected": exp, "checks": checks, "trace": t,
                        "response": st["response"]})
    out = ROOT / "eval" / "results" / f"live_smoke_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    out.write_text(json.dumps({"settings": s.public_summary(), "manifest": manifest, "all_passed": ok,
                               "records": records}, indent=2), encoding="utf-8")
    print(f"\n{'ALL PASSED' if ok else 'SOME CHECKS FAILED'} - evidence saved to {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
