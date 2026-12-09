from shopunow.generator import PERSONAL_RECORD_NOTE, GroundedGenerator, _AnswerDraft, grounding_check
from shopunow.llm import LLMError
from shopunow.schemas import RetrievedFAQ

SRC = [
    RetrievedFAQ(id="BIL-07", department="billing", audience="customer", policy_ref="BIL-P4", similarity=0.74,
                 question="How long does a refund take to reach my account?",
                 answer="After a refund is initiated it reaches your original payment method in 1-3 business days for UPI, "
                        "5-7 business days for cards and net banking, and within 24 hours for gift cards."),
    RetrievedFAQ(id="BIL-08", department="billing", audience="customer", policy_ref="BIL-P4", similarity=0.60,
                 question="How will I be refunded for a Cash on Delivery order?",
                 answer="Cash on Delivery orders are refunded to the bank account you provide within 5-7 business days."),
]


class FakeLLM:
    model = "fake"

    def __init__(self, draft=None, error=None):
        self.draft, self.error, self.calls = draft, error, 0

    def complete_json(self, system, user, schema):
        self.calls += 1
        if self.error:
            raise LLMError(self.error)
        return self.draft


def test_evidence_gate_blocks_weak_retrieval_without_llm_call():
    llm = FakeLLM(_AnswerDraft(answer="x", cited_ids=["BIL-07"], insufficient=False))
    weak = [SRC[0].model_copy(update={"similarity": 0.20})]
    a = GroundedGenerator(llm, min_similarity=0.45).generate("Do you charge a card fee?", "billing", weak)
    assert a.insufficient_evidence and a.source == "evidence_gate" and llm.calls == 0
    assert "does not establish" in a.text


def test_valid_grounded_answer_passes():
    llm = FakeLLM(_AnswerDraft(answer="UPI refunds arrive in 1-3 business days after initiation.", cited_ids=["BIL-07"], insufficient=False))
    a = GroundedGenerator(llm, 0.45).generate("UPI refund time?", "billing", SRC)
    assert a.source == "llm" and a.cited_ids == ["BIL-07"] and a.grounding.status == "pass"


def test_invented_number_is_rejected_and_falls_back():
    llm = FakeLLM(_AnswerDraft(answer="UPI refunds arrive within 10 minutes.", cited_ids=["BIL-07"], insufficient=False))
    a = GroundedGenerator(llm, 0.45).generate("UPI refund time?", "billing", SRC)
    assert a.source == "extractive_fallback" and a.cited_ids == ["BIL-07"]
    assert "rejected" in a.grounding.note


def test_citation_of_unretrieved_id_is_rejected():
    g = grounding_check("Refunds take 1-3 business days.", ["BIL-99"], SRC)
    assert g.status == "fail" and g.invalid_ids == ["BIL-99"]


def test_id_existing_is_not_the_same_as_support():
    # BIL-08 exists and was retrieved, but it does not contain "24": number check fails.
    g = grounding_check("Gift card refunds arrive within 24 hours.", ["BIL-08"], SRC)
    assert g.cited_ids_valid and g.status == "fail" and g.unsupported_numbers == ["24"]


def test_llm_says_insufficient():
    llm = FakeLLM(_AnswerDraft(answer="", cited_ids=[], insufficient=True))
    a = GroundedGenerator(llm, 0.45).generate("Can I get a refund in bitcoin?", "billing", SRC)
    assert a.insufficient_evidence


def test_provider_failure_gives_labelled_extractive_answer():
    a = GroundedGenerator(FakeLLM(error="provider unreachable"), 0.45).generate("refund time", "billing", SRC)
    assert a.source == "extractive_fallback" and a.error and a.text.startswith("After a refund")


def test_personal_record_note_added():
    a = GroundedGenerator(None, 0.45).generate("Has my refund for order 4471 been processed?", "billing", SRC, True)
    assert PERSONAL_RECORD_NOTE in a.text


def test_no_results_is_insufficient():
    a = GroundedGenerator(None, 0.45).generate("anything", "hr", [])
    assert a.insufficient_evidence


def test_numbers_from_the_users_question_may_be_repeated():
    cod = [RetrievedFAQ(id="BIL-02", department="billing", audience="customer", policy_ref="BIL-P1", similarity=0.7,
                        question="Is Cash on Delivery available for my order?",
                        answer="Cash on Delivery is available for orders up to Rs. 10,000.")]
    text = "No - an order of Rs. 12,000 is above the Rs. 10,000 Cash on Delivery limit."
    assert grounding_check(text, ["BIL-02"], cod, query="Is COD available for Rs. 12,000?").status == "pass"
    assert grounding_check(text, ["BIL-02"], cod, query="Is COD available?").status == "fail"
