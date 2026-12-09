"""Streamlit UI flows driven by streamlit.testing (headless). Needs a built index for the
configured embedder; skipped otherwise. Runs in rules-only mode, so no API key is needed."""
import pytest

from shopunow.config import get_settings
from shopunow.embeddings import get_embedder
from shopunow.vectorstore import FAQStore, IndexNotReady

from .conftest import ROOT


def _index_ready():
    try:
        s = get_settings()
        FAQStore(s, get_embedder(s)).check_ready()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _index_ready(), reason="vector index not built for this embedder")


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("CLASSIFIER_MODE", "rules")
    monkeypatch.setenv("TRACE_LOGGING", "0")
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()


def _ask(at, q, audience="customer"):
    at.sidebar.radio[0].set_value(audience)
    at.text_area[0].input(q)
    [b for b in at.button if b.label == "Ask"][0].click().run()
    return at


def _submit(at):
    [b for b in at.button if b.label == "Submit details"][0].click().run()


def test_negative_billing_opens_form_then_validates_then_confirms_once(app):
    at = _ask(app, "This is ridiculous - you charged my card twice and nobody is fixing it!")
    assert any("frustrating" in e.value for e in at.error)
    at.text_input[0].input("")
    at.text_input[1].input("not-an-email")
    at.text_input[2].input("12")
    _submit(at)
    reds = [c.value for c in at.caption if c.value.startswith(":red")]
    assert any("enter your name" in r for r in reds) and any("valid" in r for r in reds)
    assert not at.success
    at.text_input[0].input("Asha Rao")
    at.text_input[1].input("asha.rao@example.com")
    at.text_input[2].input("+91 90000 00001")
    at.checkbox[0].check()
    _submit(at)
    assert len(at.success) == 1 and "SUN-" in at.success[0].value
    at.run()  # browser rerun
    assert len(at.success) == 1
    desk = at.session_state["desk"]
    assert len(desk.tickets()) == 1


def test_polite_unsupported_opens_same_form_for_different_reason(app):
    at = _ask(app, "Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks!")
    assert any("outside what this assistant can answer" in e.value for e in at.error)
    assert any(b.label == "Submit details" for b in at.button)
