"""Typed contracts shared by every component (Pydantic v2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Sentiment = Literal["positive", "neutral", "negative"]
Department = Literal["hr", "it", "billing", "shipping", "unsupported"]
Audience = Literal["customer", "employee"]
Branch = Literal["rag", "escalate", "clarify", "empty"]

SUPPORTED_DEPARTMENTS: tuple[str, ...] = ("hr", "it", "billing", "shipping")

DEPARTMENT_NAMES = {
    "hr": "Human Resources",
    "it": "IT Support",
    "billing": "Billing & Payments",
    "shipping": "Shipping & Delivery",
    "unsupported": "Unsupported / unknown",
}

DEPARTMENT_AUDIENCE = {"hr": "employee", "it": "employee", "billing": "customer", "shipping": "customer"}

# Which departments a session of each audience may retrieve from.
# Customers: customer-facing FAQs only. Employees: their own departments plus the
# customer-facing ones (staff are also shoppers and help shoppers). Reversible design choice.
AUDIENCE_ACCESS: dict[str, tuple[str, ...]] = {
    "customer": ("billing", "shipping"),
    "employee": ("hr", "it", "billing", "shipping"),
}


class FAQ(BaseModel):
    id: str = Field(pattern=r"^(HR|IT|BIL|SHP)-\d{2}$")
    department: Literal["hr", "it", "billing", "shipping"]
    department_name: str
    audience: Audience
    question: str = Field(min_length=10)
    answer: str = Field(min_length=10)
    policy_ref: list[str] = Field(min_length=1)
    dataset_version: str

    def embedding_text(self) -> str:
        """The exact text that is embedded for this FAQ (question + answer)."""
        return f"Question: {self.question}\nAnswer: {self.answer}"


class Classification(BaseModel):
    """Structured output of the classifier. LLM judgment lives here; policy does not."""

    sentiment: Sentiment
    department: Department
    ambiguous: bool = False
    candidate_departments: list[Department] = Field(default_factory=list)
    personal_record_request: bool = False
    sentiment_cues: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("sentiment", "department", mode="before")
    @classmethod
    def _lower(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class ClassifierResult(BaseModel):
    classification: Classification
    source: Literal["llm", "rules", "rules_fallback"]
    model: str | None = None
    error: str | None = None
    latency_ms: float = 0.0


class RouteDecision(BaseModel):
    branch: Branch
    reasons: list[str] = Field(default_factory=list)
    department: Department | None = None
    candidates: list[str] = Field(default_factory=list)


class RetrievedFAQ(BaseModel):
    id: str
    department: str
    audience: str
    question: str
    answer: str
    policy_ref: str
    similarity: float


class Grounding(BaseModel):
    status: Literal["pass", "warn", "fail", "not_applicable"]
    cited_ids_valid: bool = True
    invalid_ids: list[str] = Field(default_factory=list)
    unsupported_numbers: list[str] = Field(default_factory=list)
    note: str = ""


class AnswerResult(BaseModel):
    text: str
    cited_ids: list[str] = Field(default_factory=list)
    source: Literal["llm", "extractive_fallback", "evidence_gate"]
    insufficient_evidence: bool = False
    grounding: Grounding
    error: str | None = None
