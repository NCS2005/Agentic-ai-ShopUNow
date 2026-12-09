"""ShopUNow Agentic AI Assistant - Streamlit demo UI.

Run (Windows PowerShell, from the project folder):
    .\\.venv\\Scripts\\python.exe -m streamlit run app.py
"""
from __future__ import annotations

import html
import streamlit as st

from shopunow.config import get_settings
from shopunow.escalation import DELIVERY_STATUS, HandoffDesk, new_escalation_id, validate_contact
from shopunow.graph import build_agent
from shopunow.schemas import DEPARTMENT_NAMES
from shopunow.vectorstore import IndexNotReady

st.set_page_config(page_title="ShopUNow Assistant", page_icon="🛍️", layout="wide")

EXAMPLES = {
    "customer": [
        "How long does a refund take to reach my UPI account?",
        "I'm furious - my refund still hasn't reached my UPI account!",
        "Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks!",
        "My parcel is late. Where can I check the delivery policy?",
    ],
    "employee": [
        "Where can I download my payslip?",
        "My salary payment hasn't come into my bank account this month, what should I do?",
        "I log into PeoplePortal but it says access denied.",
        "Do employees get a discount on ShopUNow products?",
    ],
}


@st.cache_resource(show_spinner="Loading embedding model and vector index...")
def get_agent(force_rules: bool):
    return build_agent(force_rules=force_rules)


def mask_email(e: str) -> str:
    user, _, dom = e.partition("@")
    return (user[:1] + "***@" + dom) if dom else "***"


def init_state():
    st.session_state.setdefault("desk", HandoffDesk())
    st.session_state.setdefault("last", None)
    st.session_state.setdefault("form_errors", {})


init_state()
settings = get_settings()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Demo controls")
    audience = st.radio("Who is asking?", ["customer", "employee"], format_func=str.title,
                        help="Demo stand-in for authenticated identity. It is NOT authorization.")
    st.caption("⚠️ Demo selector only. A real deployment would take the audience from a verified sign-in "
               "(SSO for staff, customer login), never from a user-chosen toggle.")
    mode = st.radio("Classifier", ["auto", "rules"],
                    format_func=lambda m: "Auto (LLM if key present)" if m == "auto" else "Rules only (offline contingency)")
    st.divider()
    st.subheader("Status")
    st.write(f"LLM: `{settings.llm_model}` · key present: **{'yes' if settings.llm_configured else 'no'}**")
    try:
        agent, manifest = get_agent(mode == "rules")
    except IndexNotReady as e:
        st.error(str(e))
        st.stop()
    st.write(f"Index: {manifest['record_count']} FAQs · `{manifest['embedding_model'].split('/')[-1]}` "
             f"({manifest['embedding_backend']}) · data `{manifest['dataset_sha256'][:12]}`")
    with st.expander("Example questions"):
        for ex in EXAMPLES[audience]:
            st.code(ex, language=None)

# ------------------------------------------------------------------ main
st.title("🛍️ ShopUNow Assistant")
st.caption("FICTIONAL retailer · Agentic RAG capstone demo · answers come only from the synthetic ShopUNow FAQ knowledge base")

with st.form("ask_form"):
    query = st.text_area("Your question", height=80, placeholder="e.g. How do I return an item?")
    asked = st.form_submit_button("Ask", type="primary")
if asked:
    st.session_state.last = agent.run(query, audience)
    st.session_state.form_errors = {}

res = st.session_state.last
desk: HandoffDesk = st.session_state.desk

if res:
    tr = res["trace"]
    if tr.get("classifier_source") == "rules_fallback":
        st.warning("LLM unavailable - this query was classified by the offline keyword rules, NOT by the LLM. "
                   f"Reason: {tr.get('classifier_error')}")
    elif tr.get("classifier_source") == "rules":
        st.info("Rules-only mode: classification by keyword rules (no LLM call).")

    outcome = res.get("outcome")
    if outcome == "rag_answered":
        st.success(f"Answered from the {DEPARTMENT_NAMES[tr['department']]} knowledge base")
        st.markdown(res["response"])
        ans = res["answer"]
        label = {"llm": "LLM answer grounded in the cited FAQs", "extractive_fallback": "Top FAQ shown verbatim (no LLM generation)"}
        st.caption(f"{label.get(ans['source'], ans['source'])} · cited: {', '.join(ans['cited_ids'])} · "
                   f"grounding check: **{ans['grounding']['status']}** - {ans['grounding']['note']}")
        with st.expander("Sources retrieved (verify the answer against these)", expanded=True):
            for r in res["retrieval"]["results"]:
                mark = "✅ cited" if r["id"] in ans["cited_ids"] else "· not cited"
                # FAQ text is escaped before it reaches the one place HTML is allowed (<small>), so even an
                # edited or untrusted FAQ file cannot inject markup or script into the page.
                q, a = html.escape(str(r["question"])), html.escape(str(r["answer"]))
                ref = html.escape(str(r["policy_ref"]))
                st.markdown(f"**{html.escape(r['id'])}** ({DEPARTMENT_NAMES[r['department']]}, similarity {r['similarity']:.3f}) {mark}  \n"
                            f"*Q:* {q}  \n*A:* {a}  \n<small>policy: {ref}</small>",
                            unsafe_allow_html=True)
    elif outcome == "rag_insufficient_evidence":
        st.warning(res["response"])
        if st.button("Connect me to a human agent"):
            res["escalation"] = {"escalation_id": new_escalation_id(), "reasons": ["user_requested_after_insufficient_evidence"],
                                 "department": tr["department"]}
            res["outcome"] = "escalated"
            st.rerun()
    elif outcome == "clarify":
        st.info(res["response"])
    elif outcome == "empty_query":
        st.info(res["response"])

    if res.get("outcome") == "escalated":
        esc = res["escalation"]
        st.error(res["response"] if esc["reasons"][0] != "user_requested_after_insufficient_evidence"
                 else "Connecting you to a human agent. Please share your contact details below.")
        existing = {t.escalation_id: t for t in desk.tickets()}.get(esc["escalation_id"])
        if existing is None:
            with st.form(f"handoff_{esc['escalation_id']}"):
                st.subheader("Request a call-back")
                errs = st.session_state.form_errors
                name = st.text_input("Full name")
                if "name" in errs: st.caption(f":red[{errs['name']}]")
                email = st.text_input("Email")
                if "email" in errs: st.caption(f":red[{errs['email']}]")
                phone = st.text_input("Phone number")
                if "phone" in errs: st.caption(f":red[{errs['phone']}]")
                pref = st.radio("Preferred contact", ["email", "phone"], horizontal=True)
                consent = st.checkbox("ShopUNow may contact me about this request")
                if "consent" in errs: st.caption(f":red[{errs['consent']}]")
                st.caption("Demo: details stay in this browser session only. Nothing is sent to anyone.")
                sent = st.form_submit_button("Submit details")
            if sent:
                contact, errors = validate_contact(name, email, phone, pref, consent)
                st.session_state.form_errors = errors
                if errors:
                    st.error("Please fix the highlighted fields and submit again.")
                    st.rerun()
                else:
                    desk.submit(esc["escalation_id"], contact, res["query"], esc["reasons"], esc.get("department"))
                    st.rerun()
        else:
            c = existing.contact
            st.success(f"Thank you, {c.name}. We have received your details - email **{c.email}**, phone **{c.phone}**, "
                       f"preferred contact **{c.preferred_contact}**. Someone from ShopUNow will reach out to you soon. "
                       f"Reference: **{existing.ticket_id}**")
            st.caption(f"What actually happened: {DELIVERY_STATUS}.")

    with st.expander("Trace (what the agent decided)"):
        st.json(tr)

with st.expander(f"Simulated human-agent queue - this session ({len(desk.tickets())} tickets, {desk.submit_attempts} submit clicks)"):
    for t in desk.tickets():
        st.markdown(f"**{t.ticket_id}** · {', '.join(t.reasons)} · dept: {t.department} · "
                    f"{mask_email(t.contact.email)} · {t.created_at_utc}  \n> {t.query}")
    st.caption(DELIVERY_STATUS)
