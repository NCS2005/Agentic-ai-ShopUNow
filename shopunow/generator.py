"""Grounded answer generation for the RAG branch.

Order of operations
1. Evidence gate (code): if no FAQ was retrieved or the best similarity is below the threshold,
   say the knowledge base does not establish an answer. No LLM call.
2. Generation (LLM): answer ONLY from the retrieved FAQs and return the IDs it relied on.
3. Grounding check (code): cited IDs must be among the retrieved IDs, and every number in the
   answer must appear in the cited FAQs. A failed check falls back to the top FAQ's own text.
If the LLM is unavailable, an extractive fallback returns the top FAQ answer, labelled as such.
"""
from __future__ import annotations

import re

from pydantic import BaseModel

from .llm import LLMClient, LLMError
from .schemas import DEPARTMENT_NAMES, AnswerResult, Grounding, RetrievedFAQ
from .textnum import extract_numbers

GENERATOR_SYSTEM_PROMPT = """You are ShopUNow's support assistant (ShopUNow is a FICTIONAL retailer).
Answer the user's question using ONLY the FAQ sources provided. Rules:
1. Use only facts stated in the sources. Do not add policies, exceptions, dates, fees, amounts or guarantees.
2. If the sources do not answer the question, set insufficient=true and leave answer empty.
3. Put the IDs of the FAQs you actually used in cited_ids (for example ["BIL-07"]). Do not cite unused sources.
4. You cannot see any individual order, payment, refund, parcel location or payroll record. If the user asks about
   their own specific record, explain the relevant policy or process from the sources instead of claiming a status.
5. Reply in 1-4 short sentences, plain English, second person. Do not include the FAQ IDs inside the answer text."""

PERSONAL_RECORD_NOTE = (
    "Note: I can't see individual orders, payments, refunds or payroll records. Confirming your specific "
    "case needs an authenticated ShopUNow system, which this assistant is not connected to."
)


class _AnswerDraft(BaseModel):
    answer: str
    cited_ids: list[str]
    insufficient: bool


def grounding_check(text: str, cited_ids: list[str], sources: list[RetrievedFAQ], query: str = "") -> Grounding:
    """Numbers the user typed (e.g. an order value) may be repeated; every other number must come from cited FAQs."""
    by_id = {s.id: s for s in sources}
    invalid = [c for c in cited_ids if c not in by_id]
    valid = [c for c in cited_ids if c in by_id]
    support_text = " ".join(by_id[c].answer + " " + by_id[c].question for c in valid)
    unsupported = sorted(extract_numbers(text) - extract_numbers(support_text) - extract_numbers(query))
    if invalid or not valid:
        status, note = "fail", "answer cites no retrieved FAQ" if not valid else "answer cites IDs that were not retrieved"
    elif unsupported:
        status, note = "fail", "answer contains numbers not present in the cited FAQs"
    else:
        status, note = "pass", "cited IDs were retrieved; every number appears in the cited FAQs (sentence-level support not proven)"
    return Grounding(status=status, cited_ids_valid=not invalid and bool(valid), invalid_ids=invalid,
                     unsupported_numbers=unsupported, note=note)


class GroundedGenerator:
    def __init__(self, llm: LLMClient | None, min_similarity: float):
        self.llm = llm
        self.min_similarity = min_similarity

    def _insufficient(self, department: str, why: str) -> AnswerResult:
        name = DEPARTMENT_NAMES.get(department, department)
        text = (f"The ShopUNow {name} knowledge base does not establish an answer to this question, so I won't guess. "
                "You can rephrase it, or ask to be connected to a human agent who can check.")
        return AnswerResult(text=text, source="evidence_gate", insufficient_evidence=True,
                            grounding=Grounding(status="not_applicable", note=why))

    def _extractive(self, sources: list[RetrievedFAQ], personal: bool, error: str | None) -> AnswerResult:
        top = sources[0]
        text = top.answer + (f"\n\n{PERSONAL_RECORD_NOTE}" if personal else "")
        return AnswerResult(text=text, cited_ids=[top.id], source="extractive_fallback",
                            grounding=grounding_check(top.answer, [top.id], sources), error=error)

    def generate(self, query: str, department: str, sources: list[RetrievedFAQ], personal_record_request: bool = False) -> AnswerResult:
        if not sources:
            return self._insufficient(department, "retriever returned no FAQs for this department")
        if sources[0].similarity < self.min_similarity:
            return self._insufficient(
                department, f"best similarity {sources[0].similarity:.3f} < threshold {self.min_similarity:.2f}")
        if self.llm is None:
            return self._extractive(sources, personal_record_request, error="LLM not configured")

        context = "\n\n".join(f"[{s.id}] Q: {s.question}\nA: {s.answer}" for s in sources)
        user = f"FAQ sources:\n{context}\n\nUser question: {query}"
        try:
            draft = self.llm.complete_json(GENERATOR_SYSTEM_PROMPT, user, _AnswerDraft)
        except LLMError as e:
            return self._extractive(sources, personal_record_request, error=str(e)[:200])

        if draft.insufficient or not draft.answer.strip():
            return self._insufficient(department, "LLM judged that the retrieved FAQs do not answer the question")
        answer = re.sub(r"\[(?:HR|IT|BIL|SHP)-\d{2}\]", "", draft.answer).strip()
        g = grounding_check(answer, draft.cited_ids, sources, query)
        if g.status == "fail":
            fb = self._extractive(sources, personal_record_request, error=f"grounding check failed: {g.note}")
            fb.grounding.note = f"LLM draft rejected ({g.note}); showing the top FAQ verbatim instead"
            return fb
        if personal_record_request:
            answer += f"\n\n{PERSONAL_RECORD_NOTE}"
        return AnswerResult(text=answer, cited_ids=[c for c in draft.cited_ids if c in {s.id for s in sources}],
                            source="llm", grounding=g)
