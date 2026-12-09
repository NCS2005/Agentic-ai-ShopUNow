# ShopUNow Agentic AI Assistant - Project Report

**Analytics Vidhya Agentic AI Pioneer Program - Capstone: "Agentic AI Assistant for a Retail Company"**
**Learner:** Nagarjuna Chaitanya Sandeep · **Date:** 7 December 2026 · **Company in scenario:** ShopUNow (fictional)

> Evidence status at the time this report was generated: every number below was measured in the build sandbox
> (Linux, Python 3.13.18, keyword router, NumPy reference of the all-MiniLM-L6-v2 weights). **No live LLM run has
> been performed yet.** Section 8 lists the exact commands that produce the live results; after running them,
> `eval\make_summary.py` and `docs_src\build_docs.py` regenerate the tables in this report.

## 1. Problem
ShopUNow wants one assistant that answers routine questions from **internal employees** (HR, IT) and **external
customers** (billing, shipping) from company FAQs, while sending unhappy or out-of-scope users to a human. The brief
asks for: >= 4 departments (>= 2 internal, >= 2 external), 10-15 LLM-generated FAQ pairs each, a vector store with
department metadata, an agent that detects sentiment and department, escalates when sentiment is negative OR the
department is unsupported, answers with department RAG otherwise, tests on sample queries, and at least one
stretch goal. We chose **Advanced Option 2: an interactive escalation form**.

## 2. Official requirements -> implementation -> evidence
<!-- include: ../docs/acceptance_criteria.md -->

<!-- pagebreak -->
## 3. Architecture
![architecture](../docs/diagrams/architecture.png)

The design is the candidate pipeline from the brief: **user query + audience -> structured LLM classification ->
deterministic routing rule -> human escalation OR department-filtered retrieval -> grounded answer with FAQ IDs**.
LangGraph runs it as seven named nodes (`shopunow/graph.py`). The LLM only labels the message; the escalation rule
is ordinary Python (`shopunow/policy.py::decide_route`) so it is exact, auditable and unit-tested.

![routing](../docs/diagrams/routing.png)

Engineering extensions beyond the brief, each with tests: (a) **audience access** - a customer session can only
reach Billing and Shipping, so an HR question from a customer escalates (`department_not_available_for_audience`);
(b) **clarify** - an ambiguous, non-negative question spanning two allowed departments gets a clarifying question;
negative sentiment always wins; (c) **evidence gate** - if the best FAQ similarity is below 0.34 the assistant says
the knowledge base does not establish an answer; (d) **grounding check** - cited IDs must have been retrieved and
every number in the answer must appear in the cited FAQs, otherwise the top FAQ is shown verbatim.
**Failure paths:** empty query -> ask for a question (no model call); provider error or invalid JSON -> keyword
classifier, labelled `rules_fallback` in the UI and trace (never counted as an LLM result); LLM generation failure
-> top FAQ verbatim, labelled `extractive_fallback`; missing/stale index -> app stops with the rebuild command.

<!-- pagebreak -->
## 4. Dataset design
A **fictional policy sheet** (`data/policy_sheet.md`, 32 sections, version SUN-POL-2026.1) was written first. Four
saved prompts (department, audience, coverage, 12 pairs, JSON schema, consistency rules) produced **48 FAQs**
(`HR-01..HR-12`, `IT-01..`, `BIL-01..`, `SHP-01..`), each with `department, audience, question, answer,
policy_ref, dataset_version`. The validator checks counts, ID format/uniqueness, audience-department match, exact
and near-duplicate questions, policy references, and that **every number in an answer occurs in the cited policy
section** (this catches conflicting values such as "UPI refunds take 10 days" - see
`tests/test_dataset.py::test_detects_conflicting_policy_number`). Result: 0 errors, 0 warnings.

Overlaps were built in deliberately: employee payroll vs customer payments; PeoplePortal *access* (IT) vs its
*content* (HR) vs customer website login (unsupported); refund money (Billing) vs return parcel (Shipping); and
plausible unsupported topics (store hours, stock, loyalty, Facilities & Admin). Three policy sections (HR-P8, HR-P9,
IT-P8) intentionally have no FAQ, to test "supported department but insufficient evidence".

**Indexing.** Embedded text = `"Question: ...\nAnswer: ..."` with all-MiniLM-L6-v2 (384-d, unit length; cosine).
Records use the FAQ ID as their Chroma ID, so a rebuild upserts (no duplicates) and deletes IDs no longer in the
data. `index/manifest.json` records the dataset SHA-256, embedding model and backend, dimension and record count;
the app refuses to run on a stale index and prints the rebuild command.

<!-- include: ../docs/faq_walkthrough.md -->

<!-- pagebreak -->
## 5. Routing contract
| Sentiment | Department | Branch | Proven by |
|---|---|---|---|
| negative | supported | escalate (`negative_sentiment`) | six-row test + retriever spy: 0 calls |
| negative | unsupported | escalate (both reasons kept) | same |
| neutral | unsupported | escalate (`unsupported_department`) | same |
| positive | unsupported | escalate | same |
| neutral | supported | department RAG | spy: filter sent = that department; every result in it |
| positive | supported | department RAG | same |

`tests/test_routing_contract.py` runs these rows twice: on the pure policy function and through the full LangGraph
workflow with a fixed classifier and a **spy around the real Chroma store**, because a correct-looking message can
hide a wrong tool call.

## 6. Stretch goal - interactive escalation form
When the branch is `escalate`, the UI shows the reason and a form (name, email, phone, preferred contact, consent).
`escalation.py::validate_contact` returns field-level messages; the confirmation appears only after a valid
submission, echoes the details and a reference (`SUN-xxxxxxxx`), and states plainly: *simulated - stored in this
browser session only; no email, SMS, call or real agent was contacted.* Each escalation has one `escalation_id`;
`HandoffDesk.submit` is idempotent, so a rerun or double click never creates a second ticket. Contact details never
enter the trace log. Demonstrated by `tests/test_app_ui.py` (negative billing -> form -> validation errors -> valid
submit -> one confirmation after rerun; polite unsupported question -> same form, different reason).

<!-- pagebreak -->
## 7. Results (measured)
<!-- include: ../eval/results/SUMMARY.md -->

### Live vs mocked - what each number means
| Evidence | Real components | Mocked / substituted |
|---|---|---|
| 61 pytest tests | Chroma, LangGraph, Streamlit (headless), openai SDK against a local fake server | hash embedder, fixed classifier, fake provider |
| Keyword-router evaluation (44 queries) | real graph, real Chroma, all-MiniLM-L6-v2 weights | NumPy reference instead of ONNX runtime; no LLM (extractive answers) |
| Live smoke test / LLM evaluation | Gemini + ONNX embedder | - (**not run yet**) |

## 8. Failures and what they teach
* **Sarcasm (E23, missed mandatory escalation by the keyword router).** "Oh great ... Brilliant service" scored
  positive. This is the strongest argument for an LLM classifier and the reason the missed-escalation count is
  reported separately.
* **Wrong department, confident answer (E42).** "clicked a dodgy link in an email pretending to be from payroll"
  was routed to HR by keywords and answered from HR FAQs (payroll query) - a wrong but fluent answer. You detect it
  only by checking `returned_departments` against the expected department (`retrieval_after_router` metric).
* **Vocabulary gaps -> unnecessary escalations (E26 "discount code", E27 "week off", E44).** Keywords found no
  department; embeddings with the gold department ranked the right FAQ first for E26 and E27.
* **Top-1 is weak on near-neighbour FAQs.** Gold-department Hit@1 = 17/24 vs Hit@3 = 23/24. In the BIL-07
  walkthrough, BIL-09 (cancellation refund, same UPI timeline) outranks BIL-07. The offline extractive fallback shows
  only the top FAQ, so it inherits this weakness (e.g., W5 in `docs/state_transitions.md`).
* **Question-only embeddings won top-1 (19 vs 17) but lost top-3 (21 vs 23).** We kept question+answer because the
  generator reads top-3; this is a judgment call worth revisiting with more data.
* **Evidence gate is a blunt instrument.** It caught 2 of 4 "insufficient evidence" queries with the keyword router
  (the other 2 never reached retrieval). The threshold was tuned on only 2 negative dev examples.
* **Grounding check example.** BIL-07's answer (UPI 1-3, cards/net banking 5-7 business days, gift cards 24 hours,
  initiation 2 business days) was checked number by number against policy section BIL-P4 by the validator; the same
  check runs on every LLM answer at runtime. It does not prove sentence-level support.

## 9. Limitations
Synthetic data written and labelled by the same AI-assisted process (manual review pending, flagged items listed in
`docs/sentiment_labelling_policy.md`); 44 queries is small (one error moves held-out branch accuracy by 3 points);
keyword lists and evaluation queries share an author, which flatters the baseline; the audience selector is not
authentication; escalation is simulated; no multi-turn memory; LLM results pending; Windows installation was
verified only by dependency resolution, not by running on Windows.

## 10. Reproducibility
Python 3.12 venv; `requirements.txt` (+ `requirements-lock-windows-py312.txt`); `scripts\build_index.py`
(validate + build, idempotent); `pytest -q`; `scripts\smoke_test_live.py`; `eval\run_eval.py --router rules|llm
[--generate]`; `eval\run_comparisons.py`; `eval\make_summary.py`. Held-out queries are frozen by SHA-256 in
`eval/heldout_freeze.json` (frozen with MIN_SIMILARITY=0.45; the 0.34 value was then chosen on dev only). The
pre-tuning run is kept as `eval_rules_PRE_THRESHOLD_TUNING_minsim0.45_*.json`; note that its held-out metrics
were printed during development, although the tuning script reads dev items only.
Dataset hash `82aa74e1b5e2...`; embedding model sentence-transformers/all-MiniLM-L6-v2.

**AI assistance:** code, data, evaluation set and documents were produced with an AI assistant (Claude) under the
learner's direction. What the learner has personally run and verified should be recorded before submission.
