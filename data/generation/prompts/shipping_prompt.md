# Generation prompt — Shipping & Delivery (customer)

Filled from `_template.md`. Policy sections SHP-P1 to SHP-P8 from `data/policy_sheet.md` were appended verbatim below this prompt.

---


Act as an expert who runs the **Shipping & Delivery** department of **ShopUNow**, a FICTIONAL retail
company in India that sells clothing, DIY supplies, books and toys online and in stores.
This department serves **EXTERNAL CUSTOMERS who buy from ShopUNow**.

Write exactly **12** frequently asked question-answer pairs that customers would
realistically ask this department.

Coverage — include at least one question on each of: order tracking; missing tracking updates; standard delivery time; express delivery and fees; delayed parcels; damaged parcels; wrong items; returns; return pickups; address changes; missed deliveries; international shipping.

Consistency constraints (mandatory):
1. Use ONLY facts stated in the policy sections pasted below (SHP-P1 to SHP-P8). Do not invent any
   number, date, fee, time limit, system name, exception or guarantee that is not in those sections.
2. Every number you write in an answer must appear in the policy section(s) you cite.
3. Cite the section ID(s) each answer relies on in `policy_ref`.
4. No real company names, real people, real phone numbers, real email addresses or real URLs.
5. Questions must be distinct (no near-duplicates) and written the way customers would speak.
6. Answers: 1-3 sentences, plain English, second person ("you").
7. Where a question touches a neighbouring department (refund amounts and refund timelines belong to Billing & Payments), answer only this department's
   part and point to the other topic without restating its numbers.

Output schema — return ONLY a JSON array of 12 objects, no prose:
```json
[{"id": "SHP-01", "department": "shipping", "department_name": "Shipping & Delivery",
  "audience": "customer", "question": "...", "answer": "...", "policy_ref": ["SHP-P1"]}]
```
IDs run SHP-01 to SHP-12.
