# FAQ generation prompt template (shared by all four departments)

The four department prompts in this folder are this template with the `{...}` fields filled in.
The policy sections named in `{policy_sections}` are pasted verbatim from `data/policy_sheet.md`
underneath the prompt when it is sent to the model.

---

Act as an expert who runs the **{department_name}** department of **ShopUNow**, a FICTIONAL retail
company in India that sells clothing, DIY supplies, books and toys online and in stores.
This department serves **{audience_description}**.

Write exactly **{n_pairs}** frequently asked question-answer pairs that {audience_short} would
realistically ask this department.

Coverage — include at least one question on each of: {coverage}.

Consistency constraints (mandatory):
1. Use ONLY facts stated in the policy sections pasted below ({policy_sections}). Do not invent any
   number, date, fee, time limit, system name, exception or guarantee that is not in those sections.
2. Every number you write in an answer must appear in the policy section(s) you cite.
3. Cite the section ID(s) each answer relies on in `policy_ref`.
4. No real company names, real people, real phone numbers, real email addresses or real URLs.
5. Questions must be distinct (no near-duplicates) and written the way {audience_short} would speak.
6. Answers: 1-3 sentences, plain English, second person ("you").
7. Where a question touches a neighbouring department ({neighbour_note}), answer only this department's
   part and point to the other topic without restating its numbers.

Output schema — return ONLY a JSON array of {n_pairs} objects, no prose:
```json
[{"id": "{id_prefix}-01", "department": "{department_key}", "department_name": "{department_name}",
  "audience": "{audience_key}", "question": "...", "answer": "...", "policy_ref": ["{id_prefix}-P1"]}]
```
IDs run {id_prefix}-01 to {id_prefix}-{n_pairs:02d}.
