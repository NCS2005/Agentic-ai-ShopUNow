from shopunow.classifier import QueryClassifier
from shopunow.escalation import DELIVERY_STATUS, HandoffDesk, validate_contact
from shopunow.generator import GroundedGenerator
from shopunow.graph import ShopUNowAgent

from .conftest import FixedClassifier, SpyRetriever

GOOD = dict(name="Asha Rao", email="asha.rao@example.com", phone="+91 90000 00001", preferred_contact="phone", consent=True)


def test_valid_contact():
    c, errs = validate_contact(**GOOD)
    assert errs == {} and c.phone == "+919000000001"


def test_missing_and_invalid_fields_give_messages():
    c, errs = validate_contact(name="", email="asha@", phone="12ab", preferred_contact="fax", consent=False)
    assert c is None
    assert set(errs) == {"name", "email", "phone", "preferred_contact", "consent"}
    assert "valid" in errs["email"]


def test_double_submit_is_idempotent():
    desk = HandoffDesk()
    c, _ = validate_contact(**GOOD)
    t1, created1 = desk.submit("esc-1", c, "q", ["negative_sentiment"], "billing")
    t2, created2 = desk.submit("esc-1", c, "q", ["negative_sentiment"], "billing")
    assert created1 and not created2 and t1.ticket_id == t2.ticket_id
    assert len(desk.tickets()) == 1 and desk.submit_attempts == 2
    assert t1.delivery_status == DELIVERY_STATUS and "SIMULATED" in DELIVERY_STATUS


def test_different_escalations_get_different_tickets():
    desk = HandoffDesk()
    c, _ = validate_contact(**GOOD)
    a, _ = desk.submit("esc-1", c, "q1", ["negative_sentiment"], "billing")
    b, _ = desk.submit("esc-2", c, "q2", ["unsupported_department"], "unsupported")
    assert a.ticket_id != b.ticket_id


def test_trace_log_contains_no_contact_details(built_store, tmp_settings):
    agent = ShopUNowAgent(QueryClassifier(primary=FixedClassifier("negative", "billing")), SpyRetriever(built_store),
                          GroundedGenerator(None, 0.45), trace_path=tmp_settings.trace_log)
    s = agent.run("You charged me twice, this is unacceptable", "customer")
    desk = HandoffDesk()
    c, _ = validate_contact(**GOOD)
    desk.submit(s["escalation"]["escalation_id"], c, s["query"], s["escalation"]["reasons"], "billing")
    log = tmp_settings.trace_log.read_text(encoding="utf-8")
    assert "escalated" in log
    assert "asha" not in log.lower() and "90000" not in log
