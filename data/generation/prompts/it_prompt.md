# Generation prompt — IT Support (employee)

Filled from `_template.md`. Policy sections IT-P1 to IT-P7 from `data/policy_sheet.md` were appended verbatim below this prompt.

---


Act as an expert who runs the **IT Support** department of **ShopUNow**, a FICTIONAL retail
company in India that sells clothing, DIY supplies, books and toys online and in stores.
This department serves **INTERNAL EMPLOYEES of ShopUNow who use company systems, laptops and accounts**.

Write exactly **12** frequently asked question-answer pairs that employees would
realistically ask this department.

Coverage — include at least one question on each of: password reset; account lockout; password rules; VPN problems; laptop faults; lost laptop; software requests; personal software; employee portal access denied; new-joiner access; raising tickets and response times; phishing.

Consistency constraints (mandatory):
1. Use ONLY facts stated in the policy sections pasted below (IT-P1 to IT-P7). Do not invent any
   number, date, fee, time limit, system name, exception or guarantee that is not in those sections.
2. Every number you write in an answer must appear in the policy section(s) you cite.
3. Cite the section ID(s) each answer relies on in `policy_ref`.
4. No real company names, real people, real phone numbers, real email addresses or real URLs.
5. Questions must be distinct (no near-duplicates) and written the way employees would speak.
6. Answers: 1-3 sentences, plain English, second person ("you").
7. Where a question touches a neighbouring department (PeoplePortal content such as leave or payslips is HR; customer website accounts are not handled by IT), answer only this department's
   part and point to the other topic without restating its numbers.

Output schema — return ONLY a JSON array of 12 objects, no prose:
```json
[{"id": "IT-01", "department": "it", "department_name": "IT Support",
  "audience": "employee", "question": "...", "answer": "...", "policy_ref": ["IT-P1"]}]
```
IDs run IT-01 to IT-12.
