"""The six-row routing contract, tested at two levels:
1. the pure policy function, and
2. the full LangGraph workflow with a spy on the retriever (proves what was actually sent).
"""
import pytest

from shopunow.classifier import QueryClassifier
from shopunow.generator import GroundedGenerator
from shopunow.graph import ShopUNowAgent
from shopunow.policy import decide_route
from shopunow.schemas import Classification

from .conftest import FixedClassifier, SpyRetriever

SIX_ROWS = [
    # sentiment, department, audience, expected branch, expected reasons
    ("negative", "billing", "customer", "escalate", ["negative_sentiment"]),
    ("negative", "unsupported", "customer", "escalate", ["negative_sentiment", "unsupported_department"]),
    ("neutral", "unsupported", "customer", "escalate", ["unsupported_department"]),
    ("positive", "unsupported", "employee", "escalate", ["unsupported_department"]),
    ("neutral", "shipping", "customer", "rag", ["supported_department_non_negative"]),
    ("positive", "hr", "employee", "rag", ["supported_department_non_negative"]),
]


@pytest.mark.parametrize("sentiment,dept,audience,branch,reasons", SIX_ROWS)
def test_policy_six_rows(sentiment, dept, audience, branch, reasons):
    d = decide_route(Classification(sentiment=sentiment, department=dept), audience)
    assert d.branch == branch
    assert d.reasons == reasons


@pytest.mark.parametrize("sentiment,dept,audience,branch,reasons", SIX_ROWS)
def test_graph_six_rows_with_retriever_spy(built_store, sentiment, dept, audience, branch, reasons):
    spy = SpyRetriever(built_store)
    agent = ShopUNowAgent(QueryClassifier(primary=FixedClassifier(sentiment, dept)), spy,
                          GroundedGenerator(None, min_similarity=0.0), top_k=3)
    state = agent.run("How long does it take?", audience)
    assert state["decision"]["branch"] == branch
    assert state["decision"]["reasons"] == reasons
    if branch == "escalate":
        assert spy.calls == [], "retriever must never run on the escalation path"
        assert state["trace"]["retrieval_calls"] == 0
        assert state["outcome"] == "escalated"
        assert state["escalation"]["escalation_id"]
    else:
        assert len(spy.calls) == 1
        call = spy.calls[0]
        assert call["department"] == dept
        assert call["where"]["$and"][0] == {"department": {"$eq": dept}}
        assert call["result_departments"] and all(d == dept for d in call["result_departments"])
        assert all(r["department"] == dept for r in state["retrieval"]["results"])


def test_customer_cannot_retrieve_employee_faqs(built_store):
    spy = SpyRetriever(built_store)
    agent = ShopUNowAgent(QueryClassifier(primary=FixedClassifier("neutral", "hr")), spy,
                          GroundedGenerator(None, 0.0))
    s = agent.run("How many leave days do staff get?", "customer")
    assert s["decision"]["branch"] == "escalate"
    assert s["decision"]["reasons"] == ["department_not_available_for_audience"]
    assert spy.calls == []


def test_customer_filter_never_includes_employee_audience(built_store):
    spy = SpyRetriever(built_store)
    agent = ShopUNowAgent(QueryClassifier(primary=FixedClassifier("neutral", "billing")), spy,
                          GroundedGenerator(None, 0.0))
    agent.run("refund timeline", "customer")
    assert spy.calls[0]["audiences"] == ["customer"]


def test_negative_overrides_clarification(built_store):
    spy = SpyRetriever(built_store)
    clf = FixedClassifier("negative", "billing", ambiguous=True, candidate_departments=["billing", "shipping"])
    agent = ShopUNowAgent(QueryClassifier(primary=clf), spy, GroundedGenerator(None, 0.0))
    s = agent.run("Fed up! I want my money back for this order NOW", "customer")
    assert s["decision"]["branch"] == "escalate" and spy.calls == []


def test_ambiguous_non_negative_asks_clarifying_question(built_store):
    spy = SpyRetriever(built_store)
    clf = FixedClassifier("neutral", "billing", ambiguous=True, candidate_departments=["billing", "shipping"])
    agent = ShopUNowAgent(QueryClassifier(primary=clf), spy, GroundedGenerator(None, 0.0))
    s = agent.run("I want my money back for the shoes", "customer")
    assert s["outcome"] == "clarify" and spy.calls == []
    assert "Billing & Payments" in s["response"] and "Shipping & Delivery" in s["response"]


def test_empty_query_asks_for_question_without_classifying(built_store):
    clf = FixedClassifier("neutral", "billing")
    spy = SpyRetriever(built_store)
    agent = ShopUNowAgent(QueryClassifier(primary=clf), spy, GroundedGenerator(None, 0.0))
    s = agent.run("   ", "customer")
    assert s["outcome"] == "empty_query" and clf.calls == 0 and spy.calls == []
