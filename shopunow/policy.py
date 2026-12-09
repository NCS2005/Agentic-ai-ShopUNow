"""Deterministic routing policy - the ONE place where the escalation rule is enforced.

The LLM only *labels* the query (sentiment, department). Whether those labels trigger a human
hand-off is company policy, so it lives here in plain Python that can be read, tested and audited.

Official rule (brief): sentiment negative OR department not in the supported list -> human.
                       otherwise (positive/neutral + supported)            -> department RAG.
Engineering extensions (documented, not in the brief):
  * department supported but not available to this audience -> human (customer asking HR/IT).
  * ambiguous between >=2 permitted departments, not negative -> ask a clarifying question.
  * negative sentiment always wins over clarification.
"""
from __future__ import annotations

from .schemas import AUDIENCE_ACCESS, SUPPORTED_DEPARTMENTS, Classification, RouteDecision

REASON_TEXT = {
    "negative_sentiment": "the message expresses dissatisfaction, so a person should handle it",
    "unsupported_department": "the request is outside the departments this assistant supports",
    "department_not_available_for_audience": "that department's knowledge base is only available to ShopUNow employees",
}


def decide_route(c: Classification, audience: str) -> RouteDecision:
    reasons: list[str] = []
    if c.sentiment == "negative":
        reasons.append("negative_sentiment")
    if c.department not in SUPPORTED_DEPARTMENTS:
        reasons.append("unsupported_department")
    elif c.department not in AUDIENCE_ACCESS[audience]:
        reasons.append("department_not_available_for_audience")

    if reasons:  # mandatory escalation - retrieval must never run on this path
        return RouteDecision(branch="escalate", reasons=reasons, department=c.department)

    if c.ambiguous:
        allowed = [d for d in dict.fromkeys([c.department, *c.candidate_departments]) if d in AUDIENCE_ACCESS[audience]]
        if len(allowed) >= 2:
            return RouteDecision(branch="clarify", reasons=["ambiguous_department"], department=c.department, candidates=allowed)

    return RouteDecision(branch="rag", reasons=["supported_department_non_negative"], department=c.department)
