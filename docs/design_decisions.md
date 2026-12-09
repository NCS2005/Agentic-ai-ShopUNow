# Technology and design decisions (evaluator's view)

Evidence labels: **[E]** measured in this project · **[D]** documented capability of the tool · **[J]** design judgment.

## 1. LangGraph vs a plain Python state machine
* **WHAT** Runs the workflow as named nodes with conditional edges (`graph.py::_build`).
* **WHY** The brief is about routing between workflows; an explicit graph makes the routes visible, testable per node, and matches the brief's LangGraph reference architecture [J].
* **HOW** `check_input -> classify -> route -> {escalate | clarify | retrieve -> generate}`; `route` stores `decision.branch` and the conditional edge reads it.
* **WHERE** `shopunow/graph.py`.
* **WHEN wrong** For 6 nodes, a 40-line `if/else` would work equally well; LangGraph adds a dependency and version churn. It earns its place if we add multi-turn memory (checkpointers), human-in-the-loop interrupts, or retries per node [D].
* **WHICH instead** Plain Python if dependencies must be minimal. A multi-agent framework (CrewAI/AutoGen) only if departments needed autonomous multi-step tool use (e.g., an IT agent that resets passwords through APIs) - not for FAQ lookup.
* **Disadvantage / switch condition:** one more framework to version-pin; switch to plain Python if LangGraph's API breaks the build during a deadline.

## 2. Structured classification vs free text vs keyword baseline
* **WHAT/WHY** The router needs two exact labels. Free text ("I think this is probably billing...") must be parsed and can be anything; a Pydantic schema with `Literal` values rejects anything outside the contract [D].
* **HOW** `LLMClient.complete_json` asks the provider for schema-constrained JSON, validates it, retries once with a JSON instruction if the schema is rejected, else raises `LLMError` -> labelled keyword fallback.
* **Evidence** Keyword rules on the held-out set: department 25/30, branch 27/30, and one **missed mandatory escalation** (E23 sarcasm) [E]. LLM numbers: run `eval\run_eval.py --router llm` (pending).
* **Disadvantage** Latency (seconds vs ~0.1 ms) and an external dependency. **Switch** to rules-only if the provider is down during a demo (`CLASSIFIER_MODE=rules`).

## 3. Deterministic routing vs letting the LLM decide escalation
* The LLM labels; Python decides (`policy.py::decide_route`). A mandatory policy must be auditable and testable; six-row tests with a retriever spy prove the retriever is never called on escalation [E].
* **When wrong:** if routing depended on nuanced context (customer value, history), a learned or LLM policy might help - but then you would still keep hard guards in code.

## 4. One filtered collection vs separate departmental collections
* **Chosen:** one Chroma collection, filter `{"$and":[{"department":{"$eq":d}},{"audience":{"$in":[...]}}]}` applied inside the query.
* **Evidence [E]** (24 answerable queries, gold department): filtered Hit@3 = 23/24; global top-3 then filter also 23/24 but leaves fewer than 3 results in 10/24 queries; global unfiltered returns 11 wrong-department results and shows 2 employee-only FAQs to customer queries. So at this scale filtering mainly buys **scope and safety**, not hit rate.
* **Switch to separate collections/deployments** when departments have different owners, update cadences, embedding models, or access-control boundaries (e.g., HR data that must physically never be queryable by customer services), or at millions of records per tenant.

## 5. Chroma vs alternatives
| Option | Why not chosen here |
|---|---|
| **Chroma (chosen)** | pip install, persistent local folder, metadata `where` filters, no server - fits a CPU laptop demo [D] |
| Qdrant (local mode) | equally capable (payload filters), slightly more setup; choose it for production filtering/HNSW tuning or a server deployment |
| MongoDB Atlas Vector Search | MongoDB is a document (NoSQL) database; Atlas adds vector search. Needs a cloud cluster + network during the viva - unnecessary for 48 docs. "MongoDB vs NoSQL" is a category error. |
| SQLite + vector extension | smallest footprint; fewer filter conveniences and Windows extension loading friction |
* **Disadvantage of Chroma:** heavy dependency tree (onnxruntime, telemetry libs). **Switch** if install fails on the target machine.

## 6. Embeddings vs keyword lookup for 48 FAQs ("why a vector DB at all?")
* Direct answer: the brief requires a vector database, **and** paraphrases are the real problem - "discount code" vs "coupon", "week off" vs "annual leave". Keyword rules missed exactly these (E26, E27) [E], while embedding retrieval with the gold department found BIL-11 and HR-01 at rank 1 [E].
* A lookup table **would** beat RAG on exact question matches and is cheaper; at 48 FAQs brute-force cosine in NumPy would also be fine. The vector DB is justified by the requirement and by growth, not by speed at this scale [J].
* Model: all-MiniLM-L6-v2 (384-d, ~80 MB ONNX, CPU, no PyTorch). Top-1 is weak on near-neighbour FAQs (17/24) - top-3 recovers to 23/24 [E], so the LLM sees 3 sources.

## 7. Streamlit vs Flask/FastAPI for the escalation stretch goal
* Streamlit gives forms, validation messages and session state in one Python file; the mentor can try it immediately [J]. `st.form` + `HandoffDesk` idempotency handle reruns and double clicks [E: `test_app_ui.py`].
* **Switch** to FastAPI + a small frontend for Advanced Option 4 (deployed API), multiple concurrent users, or real ticket storage. Flask works too (you know it); Streamlit was simply less code.

## 8. Local vs hosted models
| | Hosted LLM (Gemini, chosen for classification/answers) | Local LLM (Ollama) |
|---|---|---|
| Setup | API key only | install + 2-5 GB model download |
| Privacy | query text leaves the laptop | stays local |
| Memory | none locally | 3B model fits 16 GB RAM / 8 GB VRAM |
| Latency | network + thinking time (measure with smoke test) | depends on GPU; CPU slower |
| Cost | free tier / per token | free |
Embeddings run locally (ONNX, CPU) because they are small and must work offline for indexing [J].
**Switch** to Ollama by changing `LLM_BASE_URL`/`LLM_MODEL` if the network is unreliable at the venue.

## 9. Evidence gate + number check
* The gate (`MIN_SIMILARITY=0.34`, tuned on dev only) blocks answers when nothing relevant was retrieved; the
  number check rejects any LLM answer containing a figure not present in its cited FAQs [E: tests].
* **Limit:** a passing check does not prove each sentence is supported; it catches invented numbers and bogus IDs.
