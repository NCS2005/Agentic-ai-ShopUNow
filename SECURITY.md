# Security

This is a learning project (Analytics Vidhya Agentic AI Pioneer capstone). ShopUNow is a fictional company,
and every policy, FAQ, name and contact detail in this repository is synthetic.

## Secrets

- The LLM API key is read only from environment variables (`LLM_API_KEY` or `GEMINI_API_KEY`), normally via a
  local `.env` file. `.env` and `.env.*` are git-ignored; only `.env.example`, which has an empty key, is committed.
- The key is never printed, logged, written to traces, or included in evaluation results. The app shows only
  whether a key is present.
- If a key is ever committed or shared by mistake, revoke it in Google AI Studio first, then remove it from git
  history. Deleting the file alone does not remove it from history.

## Personal data

- The escalation form collects a name and a phone or email in the browser session only. Tickets are simulated
  and held in memory; nothing is sent anywhere or written to disk.
- Diagnostic traces (`runtime/traces.jsonl`, git-ignored) record routing decisions and FAQ IDs, never contact
  details.
- Tests and demos use fictional contacts on the reserved `example.com` domain.

## Application safeguards

- Routing is deterministic Python (`shopunow/policy.py`). The LLM only returns labels that are validated
  against a fixed schema, so a prompt cannot make the app skip the human-escalation rule.
- Retrieval is filtered by department and audience inside the vector query, so customers cannot retrieve
  employee-only FAQs.
- Answers must cite retrieved FAQ IDs and pass a grounding check; otherwise the app refuses or shows the FAQ
  text verbatim.
- FAQ text is HTML-escaped before rendering. User input is never rendered as raw HTML.
- No `eval`, `exec`, `pickle` loading or shell commands run on user input.

## Dependencies

Checked with `pip-audit` against `requirements-lock-windows-py312.txt` (December 2026):

- `python-dotenv` was upgraded to 1.2.2 to fix PYSEC-2026-2270. The project only calls `load_dotenv`, not
  the affected `set_key`/`unset_key`.
- `chromadb` 1.5.9 has open advisories (PYSEC-2026-311, -3813, -3814, -3815) with no fixed release yet.
  All of them concern Chroma's HTTP server: its REST endpoints and multi-tenant authorization. This project
  uses Chroma in-process through `PersistentClient` and never starts a Chroma server, so those endpoints do
  not exist here. Do not expose a Chroma server to a network while these advisories are open.

## Known limits

- The app has no authentication or rate limiting. It is meant for local demos, not public hosting. Add both
  before deploying it anywhere reachable from the internet.
- LLM output can still be wrong; it is grounded and checked, but not guaranteed.

## Reporting

Please report a security concern privately through GitHub's "Report a vulnerability" option on this
repository, rather than in a public issue.
