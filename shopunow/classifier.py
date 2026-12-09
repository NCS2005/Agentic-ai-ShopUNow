"""Query classification: structured LLM classifier + deterministic keyword baseline/fallback.

The classifier answers two independent questions - sentiment and department - and a few
helper flags. It does NOT decide what happens next; shopunow/policy.py does that.
"""
from __future__ import annotations

import re
import time
from typing import Literal

from pydantic import BaseModel, ValidationError, field_validator

from .llm import LLMClient, LLMError
from .schemas import Classification, ClassifierResult

# --------------------------------------------------------------------------- LLM classifier

CLASSIFIER_SYSTEM_PROMPT = """You are the query classifier for the assistant of ShopUNow, a FICTIONAL Indian retailer
(clothing, DIY, books, toys). You only LABEL the user's message. You do not answer it and you do not
decide routing.

DEPARTMENTS (choose exactly one value for `department`):
- hr: Human Resources, serves EMPLOYEES - leave, sick leave, leave balance, salary/payroll dates, payslips,
  payroll discrepancies, onboarding, performance reviews, bank details for salary, resignation and notice
  period, internal transfers, employee discount.
- it: IT Support, serves EMPLOYEES - ShopUNow ID passwords and lockouts, VPN, company laptops, software
  requests, PeoplePortal / internal application ACCESS problems, phishing, company email on phones.
- billing: Billing & Payments, serves CUSTOMERS - payment methods, Cash on Delivery, EMI, invoices and GST,
  duplicate charges, refunds and refund timelines, failed payments, coupons, payment security and OTPs.
- shipping: Shipping & Delivery, serves CUSTOMERS - order tracking, delivery times and fees, delays,
  damaged or wrong items, returns and return pickups, address changes, missed deliveries, international shipping.
- unsupported: anything else, e.g. store hours or locations, product stock/availability/recommendations,
  a CUSTOMER's shopping-website account sign-in or profile problems, loyalty points, warranty, external job
  applications, Facilities & Admin (access cards, desks, meeting rooms, office supplies, maintenance),
  legal or press enquiries, or small talk with no request.

DISAMBIGUATION:
- Employee salary / payslip / payroll = hr, even if the word "payment" appears. Customer payments = billing.
- Trouble signing in to PeoplePortal or internal systems = it. What is inside PeoplePortal (leave, payslips) = hr.
- A customer's own shopping-account sign-in problem = unsupported.
- Refund money or refund timing = billing. The physical return parcel or its pickup = shipping.
- The audience (customer or employee) is context. Still label the department by TOPIC, even when that
  audience does not normally use the department.

SENTIMENT (label the user's expressed attitude, not the event being described):
- negative: explicit anger, frustration, disappointment, complaint or hostility ("furious", "fed up",
  "unacceptable", "ridiculous", "not happy", "third time", sarcasm that mocks the service, threats to complain).
- neutral: factual questions or reports, INCLUDING a bad event stated without emotion
  ("My parcel is late. Where can I check the delivery policy?", "my order arrived damaged, how do I report it").
- positive: explicit gratitude, praise or enthusiasm with no complaint.
- If praise and complaint both appear, choose negative.

FLAGS:
- ambiguous=true only if the message asks about two different departments or fits two equally well; then put
  both in candidate_departments and set department to the more likely one. Otherwise ambiguous=false and
  candidate_departments=[].
- personal_record_request=true when the user asks about their OWN specific record (where their parcel is right
  now, whether their refund was processed, how much their salary was) rather than a general policy.
- sentiment_cues: up to 3 short phrases copied from the message that justify a non-neutral sentiment; [] if neutral.
"""


class _LLMClassificationOut(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"]
    department: Literal["hr", "it", "billing", "shipping", "unsupported"]
    ambiguous: bool
    candidate_departments: list[Literal["hr", "it", "billing", "shipping", "unsupported"]]
    personal_record_request: bool
    sentiment_cues: list[str]

    @field_validator("sentiment", "department", mode="before")
    @classmethod
    def _lower(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("candidate_departments", mode="before")
    @classmethod
    def _lower_list(cls, v):
        return [x.strip().lower() for x in v] if isinstance(v, list) else v


class LLMClassifier:
    source = "llm"

    def __init__(self, llm: LLMClient):
        self.llm = llm
        self.model = llm.model

    def classify(self, query: str, audience: str) -> Classification:
        out = self.llm.complete_json(
            CLASSIFIER_SYSTEM_PROMPT, f"Audience: {audience}\nMessage: {query}", _LLMClassificationOut
        )
        try:
            data = out.model_dump()
            data["sentiment_cues"] = data["sentiment_cues"][:3]
            if not data["ambiguous"]:
                data["candidate_departments"] = []
            return Classification.model_validate(data)
        except ValidationError as e:
            raise LLMError(f"classifier output failed validation: {e.errors()[0]['msg']}") from e


# --------------------------------------------------------------------------- keyword baseline

def _rx(*patterns: str) -> list[re.Pattern]:
    return [re.compile(p, re.I) for p in patterns]


# Vocabulary drawn from the policy sheet / FAQ topics and generic retail words.
DEPT_PATTERNS: dict[str, list[re.Pattern]] = {
    "hr": _rx(r"\bleaves?\b", r"\bsick\b", r"\bpayslips?\b", r"\bsalary\b", r"\bpayroll\b", r"\bappraisal\b",
              r"\bperformance\b", r"\bonboarding\b", r"\bnew joiner\b", r"\bjoining\b", r"\bresign", r"\bnotice period\b",
              r"\bdeduction\b", r"\ballowance\b", r"\bhr\b", r"\bdays? off\b", r"\btransfer\b", r"\bemployee discount\b"),
    "it": _rx(r"\bpassword\b", r"\bvpn\b", r"\blaptop\b", r"\bsoftware\b", r"\binstall", r"\baccess denied\b",
              r"\blocked\b", r"\blog ?in\b", r"\bsign ?in\b", r"\bphish", r"\bsuspicious\b", r"\bhelphub\b",
              r"\bshopunow id\b", r"\bauthenticator\b", r"\bwork email\b", r"\bit (ticket|support)\b"),
    "billing": _rx(r"\bpay(ment|ments|ing)?\b", r"\bpaid\b", r"\bupi\b", r"\bcards?\b", r"\brupay\b", r"\bemi\b",
                   r"\bcash on delivery\b", r"\bcod\b", r"\binvoices?\b", r"\bgstin?\b", r"\brefund", r"\bcharged\b",
                   r"\bbilled\b", r"\bdebited\b", r"\bcoupons?\b", r"\botp\b", r"\bcvv\b", r"\bmoney back\b"),
    "shipping": _rx(r"\btrack", r"\bdeliver", r"\bparcel", r"\bpackage\b", r"\bcourier\b", r"\bship(ped|ping|s)?\b",
                    r"\bdispatch", r"\breturn(ed|s|ing)?\b", r"\bpick ?up\b", r"\bpicked up\b", r"\bcollected\b",
                    r"\bdamaged\b", r"\bbroken\b", r"\bwrong item\b", r"\baddress\b", r"\bexpress\b",
                    r"\binternational", r"\blate\b", r"\bdelayed\b", r"\barrived?\b"),
    # topics the policy sheet lists as NOT covered by any supported department
    "unsupported": _rx(r"\bstore (hours|timings?|location)\b", r"\bopens?\b", r"\bin stock\b", r"\bstock\b",
                       r"\bavailab(le|ility) in\b", r"\bloyalty\b", r"\bwarranty\b", r"\baccess card\b", r"\bdesk\b",
                       r"\bmeeting room\b", r"\boffice supplies\b", r"\bmaintenance\b", r"\bcareers?\b",
                       r"\bjob (opening|application)", r"\bpress\b", r"\blegal\b"),
}
HOME_DEPTS = {"employee": ("hr", "it"), "customer": ("billing", "shipping")}

NEG_PATTERNS = _rx(r"\bfurious\b", r"\bangry\b", r"\bannoy", r"\bfrustrat", r"\bfed up\b", r"\bridiculous\b",
                   r"\bunacceptable\b", r"\bworst\b", r"\bterrible\b", r"\bhorrible\b", r"\bawful\b", r"\bpathetic\b",
                   r"\buseless\b", r"\bdisgust", r"\bdisappoint", r"\bsick of\b", r"\bhate\b", r"\bjoke\b",
                   r"\bnot (happy|satisfied|acceptable|ok)\b", r"\bcomplain", r"\bnever again\b", r"\brubbish\b",
                   r"\bwaste of\b", r"\bscam(med)?\b", r"!!+", r"\bagain\b.*!", r"\bthird time\b")
POS_PATTERNS = _rx(r"\bthanks?\b", r"\bthank you\b", r"\bgreat\b", r"\blove\b", r"\bawesome\b", r"\bappreciate",
                   r"\bexcellent\b", r"\bwonderful\b", r"\bamazing\b", r"\bhappy\b", r"\bbrilliant\b")
PERSONAL_PATTERNS = _rx(r"\b(has|have|did|was) my \w+( \w+)? (been )?(processed|refunded|credited|approved)",
                        r"\bwhere (exactly )?is my (order|parcel|package)\b", r"\bhow much (was|is) my\b",
                        r"\bstatus of my\b", r"\border (no\.?|number|#)\s*\d{3,}", r"\border \d{3,}")

# Sarcasm: praise that is actually a complaint. Two signals:
#   1. "Oh great/wonderful/brilliant ..." opener - almost always sarcastic in a service context.
#   2. A positive word AND an implicit-complaint marker ("another", "never actually", "still
#      hasn't", scare-quoted action like 'delivered') in the same message.
# Explicit anger in NEG_PATTERNS already wins without this.
SARCASM_LEAD_PATTERNS = _rx(r"^\s*(oh|well|wow|yeah)[,.! ]+(great|wonderful|brilliant|lovely|fantastic|"
                            r"perfect|excellent|nice|amazing)\b")
COMPLAINT_SIGNAL_PATTERNS = _rx(r"\banother\b.*\b(order|parcel|package|delivery|refund|payment|payslip|ticket|time)\b",
                                r"\bnever (actually|really|even) (arrived|came|worked|showed|happened|received)",
                                r"\bstill (haven't|hasn't|not been|never)",
                                r"\byet again\b",
                                r"['\"](delivered|working|fixed|resolved|processed|refunded|credited|"
                                r"completed|done|received|dispatched|shipped)['\"]")


class KeywordClassifier:
    """Transparent rules baseline. Also the offline fallback when the LLM is unavailable."""

    source = "rules"
    model = "keyword-rules-v1"

    def classify(self, query: str, audience: str) -> Classification:
        q = query.lower()
        neg = [m.group(0) for p in NEG_PATTERNS if (m := p.search(q))]
        pos = [m.group(0) for p in POS_PATTERNS if (m := p.search(q))]
        sarcasm_lead = [m.group(0) for p in SARCASM_LEAD_PATTERNS if (m := p.search(q))]
        complaint_signal = [m.group(0) for p in COMPLAINT_SIGNAL_PATTERNS if (m := p.search(q))]
        # Sarcasm overrides a surface-positive reading when it shows the praise is actually a complaint.
        sarcastic = bool(sarcasm_lead) or (bool(pos) and bool(complaint_signal))
        if neg:
            sentiment, cues = "negative", neg[:3]
        elif sarcastic:
            sentiment, cues = "negative", (sarcasm_lead + complaint_signal + pos)[:3]
        elif pos:
            sentiment, cues = "positive", pos[:3]
        else:
            sentiment, cues = "neutral", []

        scores = {d: float(sum(1 for p in pats if p.search(q))) for d, pats in DEPT_PATTERNS.items()}
        scores["unsupported"] *= 2.0  # an explicit not-covered topic outweighs a single generic word
        for d in HOME_DEPTS[audience]:
            if scores[d] > 0:
                scores[d] += 0.5
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        (top, s1), (second, s2) = ranked[0], ranked[1]
        department = top if s1 > 0 else "unsupported"
        ambiguous = s1 > 0 and s2 == s1 and "unsupported" not in (top, second)
        return Classification(
            sentiment=sentiment,
            department=department,
            ambiguous=ambiguous,
            candidate_departments=[top, second] if ambiguous else [],
            personal_record_request=any(p.search(q) for p in PERSONAL_PATTERNS),
            sentiment_cues=cues,
        )


# --------------------------------------------------------------------------- orchestration

class QueryClassifier:
    """Primary classifier with an explicitly labelled rules fallback."""

    def __init__(self, primary=None, fallback: KeywordClassifier | None = None):
        self.primary = primary
        self.fallback = fallback or KeywordClassifier()

    def classify(self, query: str, audience: str) -> ClassifierResult:
        t0 = time.perf_counter()
        if self.primary is None:
            c = self.fallback.classify(query, audience)
            return ClassifierResult(classification=c, source="rules", model=self.fallback.model,
                                    latency_ms=round((time.perf_counter() - t0) * 1000, 1))
        try:
            c = self.primary.classify(query, audience)
            return ClassifierResult(classification=c, source="llm", model=self.primary.model,
                                    latency_ms=round((time.perf_counter() - t0) * 1000, 1))
        except (LLMError, Exception) as e:  # any provider/validation failure -> labelled fallback
            c = self.fallback.classify(query, audience)
            return ClassifierResult(classification=c, source="rules_fallback", model=self.fallback.model,
                                    error=str(e)[:200], latency_ms=round((time.perf_counter() - t0) * 1000, 1))
