# Acceptance criteria - official brief mapped to evidence

Status key: **VERIFIED** = demonstrated by an automated test or a run in the build sandbox ·
**PENDING-LIVE** = code and command exist, needs the learner's Gemini key to produce evidence ·
**PENDING-LEARNER** = needs a human action.

## A. Official requirements (from the Analytics Vidhya brief)

| # | Official requirement | Implementation | Test / demo evidence | Status |
|---|---|---|---|---|
| O1 | >= 4 departments, >= 2 internal-employee and >= 2 external-customer | HR, IT (employee); Billing & Payments, Shipping & Delivery (customer) - `shopunow/schemas.py` | `tests/test_dataset.py::test_dataset_is_valid` | VERIFIED |
| O2 | 10-15 LLM-generated QA pairs per department; prompt states department, audience, count | 12 per dept, 48 total - `data/faqs/`; prompts `data/generation/prompts/` | validator: counts, IDs, missing fields, duplicates, numbers vs policy | VERIFIED (manual content review PENDING-LEARNER) |
| O3 | Vector DB(s) with department metadata usable for filtering | One persistent Chroma collection; metadata `department`, `audience`, ... - `shopunow/vectorstore.py` | `tests/test_vectorstore.py::test_filter_is_applied_inside_the_query` | VERIFIED |
| O4 | Agentic system accepts the user query | `ShopUNowAgent.run()` / Streamlit form | UI test `tests/test_app_ui.py` | VERIFIED |
| O5 | Identify sentiment and potential department | `LLMClassifier` (structured, Pydantic) + `KeywordClassifier` baseline | `tests/test_classifier.py`, `tests/test_llm_provider_wiring.py`; live: `scripts/smoke_test_live.py` | VERIFIED offline · PENDING-LIVE for Gemini |
| O6 | Negative OR unsupported department -> human escalation ("agent will call you back") | `shopunow/policy.py::decide_route`, `ShopUNowAgent.escalate` | six-row tests; retriever spy proves 0 retrieval calls | VERIFIED |
| O7 | Positive/neutral + supported -> department RAG workflow, answer generated | `retrieve` + `generate` nodes; `GroundedGenerator` | spy checks filter sent and every result's department; generator tests | VERIFIED (extractive offline) · PENDING-LIVE (LLM wording) |
| O8 | Test on sample queries | 44 labelled queries, `eval/run_eval.py` | `eval/results/eval_rules_latest.json` | VERIFIED (rules) · PENDING-LIVE (LLM) |
| O9 | >= 1 stretch goal | Advanced Option 2: interactive escalation form | `tests/test_escalation.py`, `tests/test_app_ui.py` | VERIFIED |
| O10 | Final walkthrough + demo with a presentation (recommended) | `ShopUNow_Mentor_Presentation.pptx`, demo runbook | - | Prepared; presenting PENDING-LEARNER |
| O11 | Mentor progress review (recommended) | - | - | Not claimed - only if the learner confirms it happened |

## B. Learner's additional requirements (this project's specification)

| Requirement | Where | Evidence | Status |
|---|---|---|---|
| Exactly 12 FAQs per department, stable IDs, policy reference | `data/faqs/*.json` | validator | VERIFIED |
| Policy sheet written first; numbers in FAQs traceable to it | `data/policy_sheet.md`, `dataset.py::validate_dataset` | `test_detects_conflicting_policy_number` | VERIFIED |
| Re-indexing never duplicates; stale index detected with recovery command | `FAQStore.build/check_ready` | `test_rebuild_does_not_duplicate`, `test_stale_index_detected_after_data_edit` | VERIFIED |
| Escalation reason kept when both conditions apply | `decide_route` | six-row test row 2 | VERIFIED |
| Empty query, provider failure, invalid output, insufficient evidence, ambiguity, audience mismatch, personal-record requests | graph + generator + classifier | dedicated tests in `tests/` | VERIFIED |
| Form: validation, confirmation only after valid submit, no duplicate on rerun/double click | `escalation.py`, `app.py` | `test_double_submit_is_idempotent`, UI test | VERIFIED |
| No contact details in diagnostic logs | `graph.py::compact_trace` | `test_trace_log_contains_no_contact_details` | VERIFIED |
| Live smoke test | `scripts/smoke_test_live.py` | dry-run against a local fake provider only | PENDING-LIVE |
| Clean extraction + startup | ZIP | extracted and tested in the Linux sandbox | VERIFIED (Linux, Python 3.13) · Windows PENDING-LEARNER |

## C. Recommended design (our choices, not required by the brief)
LangGraph state machine; Pydantic classification contract; deterministic routing; one filtered Chroma
collection; all-MiniLM-L6-v2 ONNX embeddings; evidence-similarity gate; number-level grounding check;
audience-based access list; clarify branch for ambiguous non-negative queries.

## D. Optional enhancements (not done)
Real email/WhatsApp delivery, public deployment (Advanced Option 4), multi-turn memory (Advanced Option 1),
authenticated identity, cross-encoder re-ranking.
