# ShopUNow Viva Guide - learn the project by tracing real requests

**For:** Nagarjuna Chaitanya Sandeep · **Project:** ShopUNow Agentic AI Assistant (AV Agentic AI Pioneer capstone)
Editable source: `docs_src/viva_guide.md` (rebuild the PDF with `python docs_src\build_docs.py`).

## Rapid revision sheet (read this the night before)
* **One sentence:** an agentic RAG assistant that labels each question's sentiment and department with a structured
  LLM call, applies the escalation rule in plain Python, and either opens a human-escalation form or answers from a
  department-filtered vector search with cited FAQ IDs.
* **Departments:** HR, IT (employees) · Billing & Payments, Shipping & Delivery (customers) · 12 FAQs each = 48.
* **Rule:** `negative` OR `unsupported` -> human. Otherwise -> RAG in that department. Code: `shopunow/policy.py::decide_route`.
* **Graph:** `check_input -> classify -> route -> escalate | clarify | retrieve -> generate` (`shopunow/graph.py`).
* **LLM does:** sentiment, department, ambiguity flag, personal-record flag; phrasing the answer.
  **Code does:** escalation decision, audience access, evidence gate (0.34), citation + number check, form validation.
* **Store:** one Chroma collection, metadata `department`, `audience`; filter applied *inside* the query; IDs = FAQ IDs (upsert -> no duplicates); manifest detects stale index.
* **Embeddings:** all-MiniLM-L6-v2, 384-d, unit vectors, cosine similarity = dot product. Embedded text = question + answer.
* **Stretch goal:** Advanced Option 2 - escalation form; validation; idempotent ticket; *simulated*, session-only.
* **Numbers (keyword router, held-out 30):** branch 27/30, department 25/30, sentiment 29/30, 1 missed mandatory
  escalation (E23 sarcasm). Gold-department retrieval Hit@1 17/24, Hit@3 23/24 (all eligible). LLM numbers: *only
  after your live run - never quote a number you have not seen.*
* **Honest limits:** synthetic data, small eval set, same author for labels and keywords, audience selector is not
  auth, hand-off simulated, no memory, number check != sentence-level grounding.

### 60-second spoken introduction
"ShopUNow is a fictional retailer whose staff and customers ask repetitive questions. I built an assistant that
first understands the message - is the person upset, and which department is this - using an LLM that must answer
in a fixed JSON schema. Then a few lines of ordinary Python apply the company rule: if the person is upset or the
topic is outside our four departments, a human takes over, and the user fills a short contact form. Otherwise the
system searches only that department's FAQs in a Chroma vector database and the LLM answers using just those FAQs,
showing their IDs so anyone can verify the answer. I kept policy in code rather than in the prompt so it is exact and
testable - I have tests proving the search never runs on an escalation. I evaluated it on 44 labelled questions,
including sarcasm, vocabulary clashes like salary versus customer payment, and questions the knowledge base cannot
answer, and I report the failures as well as the successes."

<!-- pagebreak -->
## 1. Concepts you must be able to separate
| Term | In general | In this project |
|---|---|---|
| Workflow | a fixed sequence of steps | the whole LangGraph graph |
| Graph node | one step that reads and updates shared state | `classify`, `route`, `retrieve`, ... methods of `ShopUNowAgent` |
| Router | chooses the next step | `route` node + `decide_route()`; the conditional edge reads `decision.branch` |
| Tool | an external capability a step calls | the vector store `search()`, the LLM API |
| Retriever | a tool that fetches relevant documents | `FAQStore.search()` with a `where` filter |
| Agent | a system that uses a model to decide actions towards a goal | the LLM decides *labels*; the graph turns labels into actions |

**What makes it agentic, honestly?** The model's judgment (sentiment, department, ambiguity) changes which path runs
and which tool is called with which arguments, and the generator decides what to say and which sources to cite.
That is the brief's *routing* pattern. Autonomy is deliberately **low**: the model cannot invent new actions, loop, or
skip the escalation rule. It is a router-based agentic workflow, not an autonomous agent - and that is the right
level for customer support with a mandatory human hand-off.

## 2. Walkthrough 1 - neutral customer billing question (answered from an FAQ)
**Audience:** customer · **Query:** "How long does a refund take to reach my UPI account?"
Recorded with the offline classifier (`scripts\sample_transitions.py --rules`); rerun without `--rules` after you add
your key to see the LLM version - the structure is identical, only `source` and the answer wording change.

| step | node (file::function) | state change / observable result |
|---|---|---|
| 1 | `graph.py::check_input` | query not empty -> continue |
| 2 | `graph.py::classify` -> `classifier.py::QueryClassifier.classify` | `sentiment=neutral, department=billing, ambiguous=false`, `source=rules` (LLM run: `source=llm`, model name) |
| 3 | `graph.py::route` -> `policy.py::decide_route` | no negative, billing is supported and allowed for customers -> `branch=rag` |
| 4 | `graph.py::retrieve` -> `vectorstore.py::FAQStore.search` | **tool call** with `where={"$and":[{"department":{"$eq":"billing"}},{"audience":{"$in":["customer"]}}]}` -> BIL-07 (0.7433), BIL-09 (0.6719), BIL-08 (0.4843) |
| 5 | `graph.py::generate` -> `generator.py::GroundedGenerator.generate` | 0.7433 >= 0.34 gate; LLM answers from the 3 FAQs and cites IDs; `grounding_check` -> pass |
| 6 | `app.py` | answer + "Sources retrieved" panel (IDs, similarity, full Q/A) + trace |

**Visible output (offline run):** "After a refund is initiated it reaches your original payment method in 1-3
business days for UPI, ..." with source **BIL-07**. Verify it against policy **BIL-P4** in `data/policy_sheet.md`.

**What the similarity numbers mean.** Each FAQ was embedded once as `Question: ...\nAnswer: ...` into a 384-number
vector of length 1. The query is embedded the same way at question time. Cosine similarity = dot product of two unit
vectors = how closely they point in the same direction (1 = same meaning, ~0 = unrelated). Chroma stores cosine
*distance* = 1 - similarity; `_to_results` converts it back.

**"Show me in the code":** `shopunow/graph.py` -> `retrieve()` builds the audience list with `allowed_audiences_for()`
and calls `self.retriever.search(...)`; `shopunow/vectorstore.py` -> `build_where()` and `search()`.

## 3. Walkthrough 2 - the same question, negative (escalates before retrieval)
**Query:** "I'm furious - my refund still hasn't reached my UPI account!"

| step | node | result |
|---|---|---|
| 2 | classify | `sentiment=negative` (cue: "furious"), `department=billing` |
| 3 | route | `decide_route`: first `if c.sentiment == "negative": reasons.append("negative_sentiment")`, then `if reasons: return RouteDecision(branch="escalate", ...)` |
| 4 | escalate | new `escalation_id`, message "...A human agent will call you back...", `retrieval_calls=0` |
| UI | `app.py` | red banner + contact form; nothing retrieved, nothing generated |

**Why does an answerable question escalate?** Because the rule is about the person, not the information. The FAQ
exists (BIL-07), but an angry customer wants acknowledgement and someone accountable; an automated policy quote
can make it worse. The brief makes negative sentiment a mandatory override.
**Proof retrieval did not run:** `tests/test_routing_contract.py::test_graph_six_rows_with_retriever_spy` wraps the
real store in `SpyRetriever` and asserts `spy.calls == []` and `trace["retrieval_calls"] == 0` for every escalate row.

## 4. Walkthrough 3 - polite request outside the supported departments
**Query:** "Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks!"
classify -> `positive`, `unsupported` -> route -> `reasons=["unsupported_department"]` -> escalate, 0 retrieval
calls. Same form, different reason text ("outside what this assistant can answer"). Positive sentiment does not
rescue it: the rule is OR, and store hours have no FAQ - answering would mean guessing.

## 5. Internal employee example and a vocabulary collision
**W4 (employee):** "Where can I download my payslip?" -> hr, rag; filter `department=hr`, audiences
`["customer","employee"]`; top HR-06 (0.8238). An employee session may read customer FAQs too (staff are shoppers);
a customer session may not read HR/IT (`AUDIENCE_ACCESS` in `schemas.py`).

**W5 vs W6 - same words, different department.**
* Employee: "My salary **payment** hasn't come into my bank account this month" -> **HR** (salary = payroll). The
  keyword fallback gets HR only because of an audience bonus; the LLM prompt has an explicit rule ("Employee salary /
  payslip / payroll = hr, even if the word payment appears").
* Customer: "My **payment** hasn't come through for my order this month" -> **Billing** -> BIL-10 (debited but order failed).
* Observed weakness: in W5 the offline top-1 was HR-11 (bank details) instead of HR-07 (payroll query). The LLM
  sees all top-3 (HR-11, HR-07, HR-05), so it can choose HR-07; the extractive fallback cannot.
* Evaluation case E42 shows the dangerous version: "clicked a dodgy link ... pretending to be from **payroll**" was
  routed to HR by keywords and got a payroll answer. Correct department: IT (phishing, IT-12).

<!-- pagebreak -->
## 6. Viva questions with spoken answers
Bold questions are the hard ones: they have a follow-up, a deeper explanation and evidence.

### A. Fundamentals
1. **What makes this system agentic? Which decisions are model-driven, which are coded, how much autonomy?**
   *Answer:* Model: sentiment, department, ambiguity, personal-record flag, answer wording and citations. Code: whether
   to escalate, which departments an audience may see, whether evidence is strong enough, whether an answer is
   accepted. Autonomy is low by design - a routing agent.
   *Follow-up:* "Then isn't it just a classifier plus search?" *Deeper:* the classifier's output chooses the tool and
   its arguments (department filter), and the generator decides grounding; that is the routing pattern the brief
   names. More autonomy (planning, loops) would add risk without benefit for FAQ support. *Evidence:* `graph.py::_build`.
2. *Difference between an agent, a node, a tool, a router, a retriever and a workflow?* See the table in section 1.
3. *What is RAG and why use it here?* Retrieve relevant FAQs, then generate an answer only from them, so answers
   follow company policy instead of the model's general knowledge, and each answer can cite its source.
4. *What is structured output?* The provider is asked for JSON matching a schema; Pydantic validates it; anything
   else is rejected - `classifier.py::_LLMClassificationOut`.
5. *Why Gemini?* It is the provider I have a key for; the code uses the OpenAI-compatible endpoint, so Groq, OpenAI
   or local Ollama work by changing three `.env` values.

### B. Dataset
6. **Why create a policy sheet before generating FAQs? How did you check for contradictions?**
   *Answer:* so every FAQ has one source of truth; then the validator checks that every number in an answer appears in
   the cited policy section. *Follow-up:* "Does that catch wrong text without numbers?" No - only numeric
   contradictions; wording needs my manual review (checklist in `generation_log.md`). *Evidence:*
   `tests/test_dataset.py::test_detects_conflicting_policy_number` injects "10 business days" into BIL-07 and the
   validator fails.
7. *Why exactly 12 per department?* Inside the brief's 10-15, equal sizes keep departments comparable.
8. *How were overlaps designed?* payroll vs payments, portal access vs content vs customer login, refund vs return pickup.
9. *Why do HR-P8, HR-P9 and IT-P8 have no FAQ?* To test "supported department, insufficient evidence" honestly.
10. **How do you know your test set measures more than memorisation of the generated questions?**
    *Answer:* the 44 queries are separate paraphrases, not copies of FAQ questions; they use different vocabulary
    ("discount code" vs "coupon", "week off" vs "annual leave"), mixed tones, sarcasm, two-part questions and
    unanswerable ones; 30 are a frozen held-out split. *Limitation:* the same AI-assisted process wrote FAQs, queries
    and labels, so wording may still be closer than real users' text - a real test needs logged customer queries.
    *Evidence:* `eval/eval_queries.jsonl`, `eval/heldout_freeze.json`.
11. *How did you label sentiment?* Attitude, not event (`docs/sentiment_labelling_policy.md`).
12. **What is the difference between negative sentiment and a negative event?** "My parcel is late. Where can I check
    the delivery policy?" describes a bad event calmly -> neutral -> RAG. "I'm furious that my parcel is late again"
    expresses anger -> negative -> human. Otherwise nearly every shipping question would escalate.

### C. Architecture
13. **Why does a negative but answerable query escalate? Show the conditional and the test.**
    `policy.py::decide_route` - `if c.sentiment == "negative": reasons.append(...)` then `if reasons: return
    RouteDecision(branch="escalate"...)`, before any RAG code. Test: six-row spy test (section 3).
14. *What happens when sentiment is positive but the department is unsupported?* Escalate, reason
    `unsupported_department` (E13, E36; W3).
15. **Which route wins for an angry but ambiguous query, and why?** Escalation. Negative is checked first and the
    clarify branch is only reachable when there are no escalation reasons. *Test:*
    `test_negative_overrides_clarification`. *Why:* asking an angry person "which department did you mean?" adds friction.
16. *Why LangGraph rather than if/else?* Named, testable nodes and visible conditional edges matching the brief's
    router diagram; honest answer: plain Python would work at this size (decision doc section 1).
17. *When would multi-agent be justified?* When departments must take independent multi-step actions with their own
    tools (e.g., an IT agent that unlocks accounts through APIs). Not for FAQ lookup.
18. *Why keep escalation out of the prompt?* A prompt is a suggestion; code is a guarantee you can unit-test.
19. *What is the audience selector, and does choosing "employee" establish authorization?* **No.** It is a demo stand-in.
    In production the audience comes from authenticated identity (SSO for staff), checked server-side; the filter
    would use the verified role, and HR answers about individuals would need per-user authorization.
20. *What is the clarify branch?* For non-negative questions spanning two allowed departments ("money back" ->
    refund or return). It asks which team, and retrieves nothing.

### D. Algorithms
21. **What does a vector represent? What are you comparing when you compute similarity?** A 384-number summary of the
    meaning of "Question + Answer" text from a sentence-transformer; similarity is the cosine of the angle between
    query and FAQ vectors (dot product, since both have length 1). *Evidence:* `docs/faq_walkthrough.md` computes the
    dot product by hand and gets the same 0.4887 Chroma returned.
22. *Why embed question + answer instead of question only?* Users borrow answer vocabulary ("UPI", "warehouse"). Our
    comparison: Q+A Hit@3 23/24 vs question-only 21/24, but question-only won Hit@1 (19 vs 17). I kept Q+A because the
    generator reads top-3; I'd revisit with more data.
23. **Why filter by department before top-k? Show a case where the order changes the result.** Ranking first and
    filtering later can leave fewer than k results or none: in our data, global top-3 then filtering left fewer than 3
    results for 10 of 24 queries. Probe: "Someone asked for my password and a one-time code by email, is that you?"
    from a customer - global top-3 is IT-01 (employee-only), BIL-12, IT-02; filtering *afterwards* leaves only BIL-12,
    and an unfiltered system would show employee FAQs to a customer. Filtering *inside* the query returns 3 billing
    FAQs. *Evidence:* `eval/results/comparisons_latest.json` (C1), `test_filter_then_rank_vs_rank_then_filter`.
24. *What is the evidence gate?* If the best similarity < 0.34 (tuned on dev), say the knowledge base does not
    establish an answer instead of generating.
25. *How was 0.34 chosen?* Dev split only; it separated 10/10 dev points; only 2 negative examples, so it is weak.

### E. Database design
26. **Why one database? When would you separate collections or deployments?** Same schema, 48 rows, metadata filter
    isolates departments. Separate when departments have different owners, refresh cycles, embedding models, legal
    access boundaries (HR data never reachable by customer services), or very large per-tenant volume.
27. *Why Chroma, not MongoDB Atlas, Qdrant or SQLite?* Local, pip-installable, persistent, metadata filters, no
    server - reliable in a live viva. MongoDB is a document NoSQL DB (Atlas adds vector search) - "MongoDB vs NoSQL"
    is not a comparison. Qdrant is the production upgrade.
28. **Why use RAG/vector search for only 48 FAQs? Could a lookup table win?** Yes, on exact matches a lookup table is
    faster and perfectly precise. But users paraphrase: keywords missed "discount code" (E26) and "week off" (E27);
    embeddings ranked the right FAQ first for both. And the brief requires a vector DB. At 48 rows, brute-force cosine
    in NumPy would also be fine - the DB is for requirements and growth, not speed.
29. *How do you prevent duplicates on rebuild?* FAQ ID = record ID, `upsert`, delete missing IDs; test rebuilds twice -> 48.
30. *How do you detect a stale index?* `manifest.json` stores dataset SHA-256 and embedder ID; `check_ready()` compares
    and raises `IndexNotReady` with the rebuild command.

### F. Testing and evaluation
31. **How would you discover that the router chose Billing when the correct department was HR?** Per query: trace
    field `department` and `returned_departments`; in evaluation: department accuracy, and `retrieval_after_router` vs
    `retrieval_oracle_department` (gold department). A gap between those two is router error, not retriever error.
    Real example E42 (keywords chose HR for an IT phishing question).
32. **How do you know a live model ran rather than a mock or fallback?** Every trace has `classifier_source`
    (`llm`, `rules`, `rules_fallback`) and the model name; the smoke test fails unless it is `llm`; LLM evaluation
    lists fallback IDs separately and computes an LLM-only subset. The UI shows a warning banner on fallback.
33. **Does displaying an FAQ ID prove every sentence is grounded?** No. "The source ID exists" (and was retrieved) is
    checked; "the source supports the answer" is only partly checked - every number must appear in the cited FAQs.
    A wrong sentence without numbers could pass. *Evidence:* `test_id_existing_is_not_the_same_as_support`.
34. *What do the deterministic tests mock?* A hash embedder, a fixed classifier, a fake OpenAI-compatible server -
    they test wiring and policy, not model quality.
35. *What metric did you use for retrieval?* Hit@k on 24 answerable queries: at least one acceptable FAQ ID in the top k.

### G. Limitations and edge cases
36. **If one FAQ states the refund timeline, can the bot confirm a particular customer's refund was processed?** No.
    It has no order/payment data. It explains the policy and adds a fixed note that confirming a specific case needs an
    authenticated system (`PERSONAL_RECORD_NOTE`), triggered by `personal_record_request` (E18).
37. **What exactly happens after the escalation form is submitted? Who receives anything?** Nobody. Fields are
    validated, a ticket object is created in the Streamlit session (`HandoffDesk`), the confirmation repeats the
    details, and says it is simulated. Nothing is emailed, written to disk, or logged with contact details.
38. **If the mentor changes one word, adds sarcasm, asks two questions, or removes the API key?** One word: usually
    same route; check the trace. Sarcasm: the LLM prompt covers it; keyword fallback fails (E23). Two questions:
    clarify, or answers the main one (E24, E41 accept either). No key: app keeps working with the labelled rules
    classifier and verbatim FAQ answers.
39. **Which result surprised you? Raw example vs expectation.** I expected BIL-07 to rank first for "I paid by UPI for
    a dress I returned..." - observed BIL-09 0.5699, BIL-10 0.5078, BIL-07 0.4887. BIL-09 also contains the UPI
    timeline, so the top-1 is acceptable but not the intended FAQ. Also question-only embeddings beat Q+A at top-1.

### H. Production changes
40. **ShopUNow adds a fifth department tomorrow - what changes?** `schemas.py` (Literal values, FAQ ID pattern, names,
    audience, `AUDIENCE_ACCESS`), `dataset.py` (`ID_PREFIX`), `textnum.py` (ID pattern), new policy sections + prompt + `data/faqs/<dept>.json`,
    classifier prompt department list, keyword patterns, rebuild index (manifest changes), new eval queries, and tests
    (six-row tests already generic). The graph and policy code do not change.
41. *What would you change for production?* Authenticated audience; a real ticketing integration with consent and
    retention rules; monitoring of fallback rate, escalation rate and grounding failures; larger human-labelled eval
    set; cross-encoder re-ranking; Qdrant or managed vector DB; rate limiting.
42. **What did you personally run and verify, what was AI-assisted, what remains unverified?** Fill in honestly before
    the viva (template in section 9).

<!-- pagebreak -->
## 7. Mock mentor dialogue
**Mentor:** Show me that an angry customer never reaches the RAG branch.

**You:** (opens `shopunow/policy.py`) The negative check adds a reason, and any reason returns `escalate` before the
RAG return. (opens `tests/test_routing_contract.py`) This test runs the real graph with a spy around the Chroma store;
for every escalate row it asserts the spy recorded zero calls. (runs `pytest -q tests/test_routing_contract.py`)

**Mentor:** What if the LLM says "Negative" with a capital N, or "angry"?

**You:** The output model lower-cases values and only accepts the three Literal labels; "angry" fails validation, the
classifier raises `LLMError`, and the keyword fallback runs - visibly labelled `rules_fallback`.

**Mentor:** Your filter is just metadata. Could a customer read HR FAQs?

**You:** Not through this app: customer sessions can only route to Billing/Shipping and the filter includes
`audience in ["customer"]`. But the audience comes from a demo selector - in production it must come from login.

**Mentor:** Why should I believe your accuracy numbers?

**You:** I'd say the keyword numbers are measured; the LLM ones exist only for the run I did on (date). The set is small
and AI-written, so I treat them as a smoke-level check and I show the failures - E23, E42 - rather than one percentage.

## 8. Three exercises (do them, don't just read them)
**Exercise 1 - predict, then run.** Customer: "Thanks! Can I add a coupon after I've already placed my order?"
Predict sentiment, department, branch and top FAQ before running.
*Answer key:* positive, billing, rag, BIL-11 among the sources; trace `retrieval_calls=1`, filter department billing.
Then change it to "Seriously?! Your coupon system is useless, I want to add a coupon now" -> negative -> escalate,
`retrieval_calls=0`.

**Exercise 2 - verify an answer against the policy sheet.** Ask (customer): "Can I pay cash when my Rs. 12,000 order
arrives?" Find the cited FAQ (expect BIL-02, similarity about 0.77 offline) and section BIL-P1. *Success:* you can state that COD is
available only up to Rs. 10,000, so the honest answer is "not for this order"; if the LLM answer contradicts BIL-P1,
that is a grounding failure to report. (The number check allows the 12,000 because it came from your question.)
*Bonus observation:* in rules-only mode, "Is Cash on Delivery available for an order of Rs. 12,000?" returns a
**clarify** message - the keyword "delivery" scores for Shipping as much as "cash on delivery" scores for Billing.
Predict what the LLM classifier does with the same sentence, then check the trace.

**Exercise 3 - modify one FAQ, rebuild, check the index.** Edit SHP-12's answer in `data\faqs\shipping.json` (add a
sentence without numbers). Run the app: it must stop with "Vector index is stale ... Rebuild with ...". Run
`scripts\build_index.py`. *Success:* output shows `"new": 0, "updated": 48, "count_after": 48` (no duplicates), and
`index\manifest.json` has a new `dataset_sha256`. Then add the number "15" to the answer and rebuild: validation must
fail because "15" is not in SHP-P8. Undo your edits and rebuild.

## 9. What I ran, what was AI-assisted, what is unverified (fill in before the viva)
| Item | Who/what | Status |
|---|---|---|
| Code, data, eval set, documents | produced with an AI assistant under my direction | I reviewed: ____ |
| Offline tests (61) | ran in the build sandbox (Linux, Python 3.13) | I re-ran on my laptop: ____ |
| Live smoke test with Gemini | `scripts\smoke_test_live.py` | ran on (date): ____ |
| LLM evaluation | `eval\run_eval.py --router llm` | ran on (date): ____ |
| Manual review of 48 FAQs and flagged labels | me | ____ |
| Mentor review | - | only claim if it happened |

**How to reason about an unfamiliar question:** (1) locate the step in the graph; (2) ask "is this judgment (LLM) or
policy (code)?"; (3) name the file and function; (4) name the test or metric that would reveal a failure; (5) state
the limitation honestly and what you would change.
