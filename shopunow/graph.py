"""The agentic workflow as an explicit LangGraph state machine.

    START -> check_input --(empty)--> END
                 |
              classify            (LLM judgment: sentiment + department, validated by Pydantic)
                 |
               route              (deterministic Python policy: shopunow/policy.py::decide_route)
          /      |       \\
    escalate  clarify   retrieve  (department-filtered vector search)
       |         |         |
      END       END     generate  (grounded answer + citation/number check)
                           |
                          END

Every node appends a small observable event (no hidden reasoning, no contact details).
"""
from __future__ import annotations

import json
import operator
import time
from datetime import datetime, timezone
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from .classifier import QueryClassifier
from .escalation import escalation_message, new_escalation_id
from .generator import GroundedGenerator
from .policy import decide_route
from .schemas import AUDIENCE_ACCESS, DEPARTMENT_AUDIENCE, DEPARTMENT_NAMES, Classification


class AgentState(TypedDict, total=False):
    query: str
    audience: str
    classifier: dict
    decision: dict
    retrieval: dict
    answer: dict
    escalation: dict
    outcome: str
    response: str
    events: Annotated[list, operator.add]


def allowed_audiences_for(audience: str) -> list[str]:
    return sorted({DEPARTMENT_AUDIENCE[d] for d in AUDIENCE_ACCESS[audience]})


class ShopUNowAgent:
    def __init__(self, classifier: QueryClassifier, retriever, generator: GroundedGenerator, top_k: int = 3,
                 trace_path=None):
        self.classifier = classifier
        self.retriever = retriever
        self.generator = generator
        self.top_k = top_k
        self.trace_path = trace_path
        self.graph = self._build()

    # ------------------------------------------------------------------ nodes
    def check_input(self, s: AgentState) -> AgentState:
        if not s.get("query", "").strip():
            return {"decision": {"branch": "empty", "reasons": ["empty_query"]}, "outcome": "empty_query",
                    "retrieval": {"calls": 0},
                    "response": "Please type a question - for example, \"How long does a refund take?\"",
                    "events": [{"node": "check_input", "result": "empty"}]}
        return {"events": [{"node": "check_input", "result": "ok"}]}

    def classify(self, s: AgentState) -> AgentState:
        r = self.classifier.classify(s["query"], s["audience"])
        ev = {"node": "classify", "source": r.source, "model": r.model, "sentiment": r.classification.sentiment,
              "department": r.classification.department, "ambiguous": r.classification.ambiguous,
              "latency_ms": r.latency_ms}
        if r.error:
            ev["fallback_reason"] = r.error
        return {"classifier": r.model_dump(), "events": [ev]}

    def route(self, s: AgentState) -> AgentState:
        c = Classification.model_validate(s["classifier"]["classification"])
        d = decide_route(c, s["audience"])
        return {"decision": d.model_dump(), "events": [{"node": "route", "branch": d.branch, "reasons": d.reasons}]}

    def escalate(self, s: AgentState) -> AgentState:
        reasons = s["decision"]["reasons"]
        esc = {"escalation_id": new_escalation_id(), "reasons": reasons, "department": s["decision"].get("department")}
        return {"escalation": esc, "retrieval": {"calls": 0}, "outcome": "escalated",
                "response": escalation_message(reasons),
                "events": [{"node": "escalate", "reasons": reasons, "retrieval_calls": 0}]}

    def clarify(self, s: AgentState) -> AgentState:
        names = [DEPARTMENT_NAMES[c] for c in s["decision"]["candidates"]]
        msg = ("Your question could belong to more than one team: " + " or ".join(names) +
               ". Which one do you mean? If you asked two things, please send them one at a time.")
        return {"outcome": "clarify", "retrieval": {"calls": 0}, "response": msg,
                "events": [{"node": "clarify", "candidates": s["decision"]["candidates"]}]}

    def retrieve(self, s: AgentState) -> AgentState:
        dept = s["decision"]["department"]
        audiences = allowed_audiences_for(s["audience"])
        t0 = time.perf_counter()
        results = self.retriever.search(s["query"], dept, audiences, self.top_k)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        where = getattr(self.retriever, "last_where", None)
        retrieval = {"calls": 1, "department_filter": dept, "audience_filter": audiences, "where": where,
                     "results": [r.model_dump() for r in results], "latency_ms": ms}
        return {"retrieval": retrieval,
                "events": [{"node": "retrieve", "where": where,
                            "returned": [(r.id, r.department, r.similarity) for r in results], "latency_ms": ms}]}

    def generate(self, s: AgentState) -> AgentState:
        from .schemas import RetrievedFAQ

        sources = [RetrievedFAQ.model_validate(r) for r in s["retrieval"]["results"]]
        personal = s["classifier"]["classification"]["personal_record_request"]
        t0 = time.perf_counter()
        a = self.generator.generate(s["query"], s["decision"]["department"], sources, personal)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        outcome = "rag_insufficient_evidence" if a.insufficient_evidence else "rag_answered"
        return {"answer": a.model_dump(), "outcome": outcome, "response": a.text,
                "events": [{"node": "generate", "source": a.source, "cited_ids": a.cited_ids,
                            "grounding": a.grounding.status, "latency_ms": ms}]}

    # ------------------------------------------------------------------ graph
    def _build(self):
        g = StateGraph(AgentState)
        for name in ("check_input", "classify", "route", "escalate", "clarify", "retrieve", "generate"):
            g.add_node(name, getattr(self, name))
        g.add_edge(START, "check_input")
        g.add_conditional_edges("check_input", lambda s: "end" if s.get("outcome") == "empty_query" else "classify",
                                {"end": END, "classify": "classify"})
        g.add_edge("classify", "route")
        g.add_conditional_edges("route", lambda s: s["decision"]["branch"],
                                {"escalate": "escalate", "clarify": "clarify", "rag": "retrieve"})
        g.add_edge("retrieve", "generate")
        for n in ("escalate", "clarify", "generate"):
            g.add_edge(n, END)
        return g.compile()

    def run(self, query: str, audience: str) -> dict:
        if audience not in AUDIENCE_ACCESS:
            raise ValueError(f"audience must be one of {list(AUDIENCE_ACCESS)}")
        t0 = time.perf_counter()
        state = self.graph.invoke({"query": query or "", "audience": audience, "events": []})
        state["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        state["trace"] = compact_trace(state)
        self._log(state)
        return state

    def _log(self, state: dict) -> None:
        if not self.trace_path:
            return
        try:
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)
            rec = {"ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "query": state.get("query"),
                   **state["trace"]}
            with open(self.trace_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            pass


def compact_trace(state: dict) -> dict:
    """Fields a mentor needs to audit one run. Contains no contact details."""
    cr = state.get("classifier") or {}
    c = cr.get("classification") or {}
    ret = state.get("retrieval") or {}
    ans = state.get("answer") or {}
    return {
        "audience": state.get("audience"),
        "classifier_source": cr.get("source"),
        "classifier_model": cr.get("model"),
        "classifier_error": cr.get("error"),
        "sentiment": c.get("sentiment"),
        "department": c.get("department"),
        "ambiguous": c.get("ambiguous"),
        "personal_record_request": c.get("personal_record_request"),
        "sentiment_cues": c.get("sentiment_cues"),
        "branch": (state.get("decision") or {}).get("branch"),
        "reasons": (state.get("decision") or {}).get("reasons"),
        "outcome": state.get("outcome"),
        "retrieval_calls": ret.get("calls", 0),
        "filter_sent": ret.get("where"),
        "returned_faq_ids": [r["id"] for r in ret.get("results", [])],
        "returned_departments": [r["department"] for r in ret.get("results", [])],
        "top_similarity": ret["results"][0]["similarity"] if ret.get("results") else None,
        "answer_source": ans.get("source"),
        "cited_ids": ans.get("cited_ids"),
        "grounding": (ans.get("grounding") or {}).get("status"),
        "total_ms": state.get("total_ms"),
    }


# ---------------------------------------------------------------------- factory

def build_agent(settings=None, force_rules: bool = False):
    """Wire real components. Raises IndexNotReady (with the fix) if the index is missing/stale."""
    from .classifier import KeywordClassifier, LLMClassifier
    from .config import get_settings
    from .embeddings import get_embedder
    from .llm import LLMClient
    from .vectorstore import FAQStore

    s = settings or get_settings()
    store = FAQStore(s, get_embedder(s))
    manifest = store.check_ready()
    llm = None
    if not force_rules and s.classifier_mode != "rules" and s.llm_configured:
        llm = LLMClient(s)
    classifier = QueryClassifier(primary=LLMClassifier(llm) if llm else None, fallback=KeywordClassifier())
    gen = GroundedGenerator(llm, s.min_similarity)
    agent = ShopUNowAgent(classifier, store, gen, top_k=s.top_k,
                          trace_path=s.trace_log if s.trace_logging else None)
    return agent, manifest
