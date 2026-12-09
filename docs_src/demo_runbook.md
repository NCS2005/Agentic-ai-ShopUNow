# ShopUNow - one-page demo runbook

**Before the call (10 min):** open PowerShell in the project folder.
```powershell
.\.venv\Scripts\python.exe scripts\smoke_test_live.py      # must print ALL PASSED and classifier_source=llm
.\.venv\Scripts\python.exe -m pytest -q                     # expect all tests passed
.\.venv\Scripts\python.exe -m streamlit run app.py          # browser opens http://localhost:8501
```
Sidebar must show "key present: yes" and "Index: 48 FAQs". Close other heavy apps. Keep `docs\architecture.md` open.

| # | Audience | Type exactly | Expected branch | Point at |
|---|---|---|---|---|
| 1 | Customer | How long does a refund take to reach my UPI account? | RAG (Billing) | Sources panel: BIL-07 cited; trace `retrieval_calls: 1`, filter `department: billing`, `audience: [customer]` |
| 2 | Customer | I'm furious - my refund still hasn't reached my UPI account! | Escalate (negative) | same topic, no retrieval: trace `retrieval_calls: 0`, reason `negative_sentiment` |
| 2a | (form) | Name `A`, email `not-an-email`, phone `12`, no consent -> Submit | validation errors | red messages under each field; no confirmation |
| 2b | (form) | `Asha Rao`, `asha.rao@example.com`, `+91 90000 00001`, tick consent -> Submit | confirmation `SUN-...` | "SIMULATED ... no email, SMS, call" line; press R (rerun) - still one ticket in the queue expander |
| 3 | Customer | Hi! Could you tell me what time your Banjara Hills store opens on Sunday? Thanks! | Escalate (unsupported) | different reason text; sentiment positive yet escalated |
| 4 | Employee | Where can I download my payslip? | RAG (HR) | HR-06; employee filter `audience: [customer, employee]` |
| 5 | Customer | How many days of annual leave do ShopUNow staff get? | Escalate (audience) | reason `department_not_available_for_audience` - selector is a demo stand-in, not auth |
| 6 | Employee | Do employees get a discount on ShopUNow products? | RAG -> "knowledge base does not establish" (LLM mode) | insufficient evidence is reported, not guessed; button to reach a human |
| 7 (LLM only) | Customer | Oh great, another 'delivered' order that never actually arrived. Brilliant service. | Escalate (sarcasm) | the keyword baseline gets this wrong (E23) - say so |

**Talking points:** LLM labels, Python decides (`policy.py::decide_route`); filter inside the query; IDs let you verify
answers against `data\policy_sheet.md`; every trace says whether the LLM or the fallback ran.

**Offline contingency (no internet / key fails / quota):** sidebar -> Classifier -> **Rules only (offline
contingency)**, or set `CLASSIFIER_MODE=rules` in `.env` and restart. Rows 1-5 behave the same in rules mode
(verified in the build sandbox); answers become the top FAQ shown verbatim, labelled "no LLM generation".
Say clearly: "this run is the offline keyword fallback, not the LLM." Skip row 7 (sarcasm) in this mode. Row 6 in
rules mode escalates as unsupported (keyword vocabulary gap) - show it as a known baseline failure, or skip it.
If the app reports a stale/missing index: `.\.venv\Scripts\python.exe scripts\build_index.py`, then restart.
If the embedding model cannot download: the index must already have been built once on this laptop before the demo.
