# How the synthetic data was generated and reviewed

| Step | What happened | Evidence |
|---|---|---|
| 1. Policy sheet | Fictional ShopUNow policies written first (32 sections, version SUN-POL-2026.1). Every number a FAQ may use is defined here. | `data/policy_sheet.md` |
| 2. Prompts | One template + four filled prompts (department, audience, coverage list, 12 pairs, JSON schema, consistency constraints, neighbour-department note). | `data/generation/prompts/` |
| 3. Generation | Generated on 2026-12-07 by Claude (Anthropic), acting on these prompts inside the AI-assisted build session (not through an API script). The brief allows LLM-generated data. | `data/faqs/*.json` |
| 4. Automated validation | `validate_dataset()`: 12 per department, ID format/prefix/uniqueness, audience matches department, no exact or near-duplicate questions, policy refs exist, **every number in an answer appears in the cited policy section**, single dataset version. Result: 0 errors, 0 warnings. | `scripts/build_index.py` output; `tests/test_dataset.py` |
| 5. Coverage gaps (deliberate) | HR-P8 (internal transfers), HR-P9 (employee discount) and IT-P8 (email on phone) have policy text but **no FAQ**. They are used to test "supported department, insufficient evidence". | validator field `policy_sections_without_faq` |
| 6. Manual review | **Pending - learner to do.** Checklist below. | - |

## Overlaps designed on purpose
* Employee payroll (HR-05/06/07) vs customer payments (BIL-*): words like *payment*, *bank account*, *credited*.
* PeoplePortal *access* (IT-09) vs PeoplePortal *content* (HR-04/06); customer website sign-in is **unsupported**.
* Refund money/timing (BIL-07/08/09) vs return parcel and pickup (SHP-08/09).
* Plausible but unsupported topics: store hours, stock, loyalty, warranty, Facilities & Admin, careers.

## Manual review checklist (tick in your own copy)
- [ ] Read all 48 answers against `policy_sheet.md`; no claim beyond the cited section.
- [ ] Wording sounds like a real employee/customer question.
- [ ] No real company, person, phone number, email address or URL anywhere.
- [ ] Neighbour-department answers point across without restating the other department's numbers.
- [ ] If you edit any FAQ: rerun `scripts\build_index.py` (validation + upsert) and `pytest`.

## Regenerating (optional)
To regenerate with your own LLM, send a filled prompt plus the cited policy sections, save the JSON array to a
*new* folder, and run the validator on it before replacing `data/faqs/`. Keep the IDs stable if you want
existing evaluation labels (acceptable FAQ IDs) to stay valid.
