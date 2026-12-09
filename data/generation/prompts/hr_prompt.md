# Generation prompt — Human Resources (employee)

Filled from `_template.md`. Policy sections HR-P1 to HR-P7 from `data/policy_sheet.md` were appended verbatim below this prompt.

---


Act as an expert who runs the **Human Resources** department of **ShopUNow**, a FICTIONAL retail
company in India that sells clothing, DIY supplies, books and toys online and in stores.
This department serves **INTERNAL EMPLOYEES of ShopUNow (store staff, warehouse staff and head-office staff)**.

Write exactly **12** frequently asked question-answer pairs that employees would
realistically ask this department.

Coverage — include at least one question on each of: leave requests; annual and sick leave entitlement; leave balance; payroll date; payslips; payroll discrepancies; onboarding documents; onboarding training; performance reviews; bank detail updates; resignation notice period.

Consistency constraints (mandatory):
1. Use ONLY facts stated in the policy sections pasted below (HR-P1 to HR-P7). Do not invent any
   number, date, fee, time limit, system name, exception or guarantee that is not in those sections.
2. Every number you write in an answer must appear in the policy section(s) you cite.
3. Cite the section ID(s) each answer relies on in `policy_ref`.
4. No real company names, real people, real phone numbers, real email addresses or real URLs.
5. Questions must be distinct (no near-duplicates) and written the way employees would speak.
6. Answers: 1-3 sentences, plain English, second person ("you").
7. Where a question touches a neighbouring department (employee salary is HR; customer payments and refunds belong to Billing & Payments; PeoplePortal sign-in problems belong to IT Support), answer only this department's
   part and point to the other topic without restating its numbers.

Output schema — return ONLY a JSON array of 12 objects, no prose:
```json
[{"id": "HR-01", "department": "hr", "department_name": "Human Resources",
  "audience": "employee", "question": "...", "answer": "...", "policy_ref": ["HR-P1"]}]
```
IDs run HR-01 to HR-12.
