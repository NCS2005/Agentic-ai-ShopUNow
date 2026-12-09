from shopunow.classifier import KeywordClassifier, QueryClassifier
from shopunow.classifier import _LLMClassificationOut, LLMClassifier
from shopunow.generator import GroundedGenerator
from shopunow.graph import ShopUNowAgent
from shopunow.llm import LLMError

from .conftest import RaisingClassifier, SpyRetriever


def test_provider_failure_falls_back_and_is_labelled():
    r = QueryClassifier(primary=RaisingClassifier()).classify("How do I track my order?", "customer")
    assert r.source == "rules_fallback" and "unreachable" in r.error
    assert r.classification.department == "shipping"


def test_fallback_is_visible_in_trace(built_store):
    agent = ShopUNowAgent(QueryClassifier(primary=RaisingClassifier()), SpyRetriever(built_store), GroundedGenerator(None, 0.0))
    s = agent.run("How do I track my order?", "customer")
    assert s["trace"]["classifier_source"] == "rules_fallback"
    assert s["trace"]["classifier_source"] != "llm"


class BadLLM:
    model = "bad"

    def complete_json(self, system, user, schema):
        raise LLMError("invalid structured output: Input should be 'positive', 'neutral' or 'negative'")


def test_invalid_llm_output_triggers_fallback():
    r = QueryClassifier(primary=LLMClassifier(BadLLM())).classify("Where is my invoice?", "customer")
    assert r.source == "rules_fallback" and "invalid structured output" in r.error


class GoodLLM:
    model = "good"

    def complete_json(self, system, user, schema):
        assert "Audience: customer" in user
        return _LLMClassificationOut(sentiment="Neutral", department="billing", ambiguous=False,
                                     candidate_departments=["shipping"], personal_record_request=False,
                                     sentiment_cues=["a", "b", "c", "d"])


def test_llm_output_is_normalised_and_validated():
    c = LLMClassifier(GoodLLM()).classify("Where is my invoice?", "customer")
    assert c.sentiment == "neutral" and c.candidate_departments == [] and len(c.sentiment_cues) == 3


def test_keyword_negative_event_vs_negative_sentiment():
    k = KeywordClassifier()
    assert k.classify("My parcel is late. Where can I check the delivery policy?", "customer").sentiment == "neutral"
    assert k.classify("I'm furious that my parcel is late again.", "customer").sentiment == "negative"


def test_keyword_payroll_vs_billing_uses_audience_prior():
    k = KeywordClassifier()
    assert k.classify("My salary payment has not arrived this month", "employee").department == "hr"


# --- sarcasm detection ---

def test_oh_great_opener_is_sarcastic_negative():
    c = KeywordClassifier().classify("Oh great, another 'delivered' order that never actually arrived. Brilliant service.", "customer")
    assert c.sentiment == "negative"


def test_praise_plus_complaint_signal_is_sarcastic_negative():
    c = KeywordClassifier().classify("Wonderful - another parcel that never actually arrived.", "customer")
    assert c.sentiment == "negative"


def test_plain_thanks_stays_positive():
    c = KeywordClassifier().classify("Thanks HR team! Where do I see how many leave days I still have?", "employee")
    assert c.sentiment == "positive"


def test_plain_love_stays_positive():
    c = KeywordClassifier().classify("Love your products! Can you deliver to my cousin in Dubai?", "customer")
    assert c.sentiment == "positive"


def test_greeting_thanks_stays_positive():
    c = KeywordClassifier().classify("Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks!", "customer")
    assert c.sentiment == "positive"
