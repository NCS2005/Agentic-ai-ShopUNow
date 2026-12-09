# ShopUNow Agentic AI Assistant (Analytics Vidhya Agentic AI Pioneer capstone)

**Learner:** Nagarjuna Chaitanya Sandeep · **Brief:** "Agentic AI Assistant for a Retail Company" · **Company:** ShopUNow (FICTIONAL)

An agentic RAG assistant that serves both internal employees and external customers. For every question it:

1. classifies **sentiment** and **department** with a structured LLM call (validated by Pydantic),
2. applies the brief's escalation rule in **plain Python** (`negative` OR `unsupported` → human),
3. either opens a **human-escalation form** (stretch goal, Advanced Option 2) or runs **department-filtered RAG**
   over one Chroma collection and answers with **cited FAQ IDs**.

Four departments, 12 synthetic FAQs each (48 total): HR and IT Support (employees), Billing & Payments and
Shipping & Delivery (customers). All policies and data are invented for this fictional company.

![architecture](docs/diagrams/architecture.png)

## Quick start - Windows PowerShell 5.1 (no activation needed)

Run from the extracted project folder. Commands call the venv's `python.exe` directly, so `Activate.ps1` is optional.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env          # then open .env in Notepad and paste your Gemini key after LLM_API_KEY=
.\.venv\Scripts\python.exe scripts\build_index.py        # validates data, downloads the 80 MB embedder once, builds index
.\.venv\Scripts\python.exe -m pytest -q                   # offline tests (no key needed)
.\.venv\Scripts\python.exe scripts\smoke_test_live.py     # LIVE check: real Gemini + retrieval + generation
.\.venv\Scripts\python.exe -m streamlit run app.py        # opens http://localhost:8501
```

No key? Everything except the live smoke test still runs: the app falls back to the keyword classifier and shows
the top FAQ verbatim, and the UI and trace say so (`classifier_source: rules` / `rules_fallback`).
`requirements-lock-windows-py312.txt` is a full pinned set resolved for Windows + Python 3.12 (binary wheels only),
if the loose install ever conflicts: `.\.venv\Scripts\python.exe -m pip install -r requirements-lock-windows-py312.txt`.

## Evaluation

```powershell
.\.venv\Scripts\python.exe eval\run_eval.py --router rules           # deterministic keyword baseline
.\.venv\Scripts\python.exe eval\run_eval.py --router llm             # LIVE structured LLM router
.\.venv\Scripts\python.exe eval\run_eval.py --router llm --generate  # LIVE router + LLM answers + grounding checks
.\.venv\Scripts\python.exe eval\run_comparisons.py                   # C1-C4 controlled comparisons
.\.venv\Scripts\python.exe eval\make_summary.py                      # writes eval\results\SUMMARY.md
```

44 labelled queries (`eval/eval_queries.jsonl`): 14 dev + 30 held-out, held-out frozen by SHA-256
(`eval/heldout_freeze.json`) before the evidence threshold was tuned on dev. Results: `eval/results/`.

## Repository map

| Path | What it is |
|---|---|
| `app.py` | Streamlit UI: audience selector, answer + sources, escalation form, trace |
| `shopunow/graph.py` | LangGraph workflow (`ShopUNowAgent`), compact trace, `build_agent()` factory |
| `shopunow/policy.py` | `decide_route()` - the escalation rule in plain Python |
| `shopunow/classifier.py` | `LLMClassifier` (structured output), `KeywordClassifier` (baseline/fallback), `QueryClassifier` |
| `shopunow/vectorstore.py` | `FAQStore`: build (upsert by ID), manifest/staleness check, department-filtered search |
| `shopunow/generator.py` | `GroundedGenerator`: evidence gate, grounded LLM answer, `grounding_check()` |
| `shopunow/escalation.py` | `validate_contact()`, `HandoffDesk` (idempotent, simulated, session-only) |
| `shopunow/llm.py` | `LLMClient.complete_json()` - one OpenAI-compatible provider (Gemini default) |
| `shopunow/embeddings.py`, `minilm_numpy.py` | all-MiniLM-L6-v2 via Chroma ONNX (default) / NumPy reference |
| `shopunow/dataset.py`, `textnum.py` | load, hash and validate the FAQs (counts, IDs, duplicates, numbers vs policy) |
| `data/policy_sheet.md` | fictional ShopUNow policy - the source of truth for every FAQ |
| `data/faqs/*.json` | the 48 FAQs |
| `data/generation/` | generation prompts + generation/review log |
| `scripts/` | build index, live smoke test, FAQ walkthrough, sample state transitions, embedder parity |
| `tests/` | 61 offline tests (routing contract, filter spy, grounding, form, provider wiring, UI) |
| `eval/` | labelled queries, freeze file, evaluation + comparison + summary scripts, results |
| `docs/` | architecture, decisions, acceptance criteria, labelling policy, walkthroughs, diagrams |
| `docs_src/` | scripts that build the diagrams, report, viva guide and runbook PDFs |

## Security and secrets

- Put your API key only in `.env`. It is git-ignored; `.env.example` stays empty. Never paste the key into
  `.env.example`, code, issues or screenshots.
- If a key is ever exposed, revoke it in Google AI Studio and create a new one.
- Everything in this repo is fictional, including the contacts in tests, which use `example.com`.
- The app is for local demos: it has no login or rate limiting. See [SECURITY.md](SECURITY.md) for the
  safeguards, the dependency audit and how to report a problem.

## Honesty notes

* The FAQ data were generated by an AI assistant (Claude) from the saved prompts and checked by the automated
  validator; they still need the learner's manual review (checklist in `data/generation/generation_log.md`).
* Escalation hand-off is **simulated**: details stay in the browser session; nobody is emailed, messaged or called.
* The demo audience selector is **not authentication**.
* Results produced in the build sandbox used the keyword router and the NumPy reference embedder (same weights as the
  ONNX default); live LLM numbers exist only after you run the live commands above.

## Rebuilding the documents (optional)
```powershell
.\.venv\Scripts\python.exe -m pip install -r docs_src\requirements-docs.txt
.\.venv\Scripts\python.exe docs_src\build_docs.py        # diagrams + report, viva guide, runbook PDFs -> docs\pdf\
node docs_src\build_deck.js                               # needs Node + pptxgenjs react react-dom react-icons sharp
```
Run `eval\make_summary.py` first so the report and deck pick up your latest (live) results. Without the optional
`apply_theme.js` helper the rebuilt deck uses Office's default theme colours.
