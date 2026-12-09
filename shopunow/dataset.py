"""Load and validate the synthetic ShopUNow FAQ knowledge base."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from .schemas import DEPARTMENT_AUDIENCE, FAQ, SUPPORTED_DEPARTMENTS
from .textnum import extract_numbers

EXPECTED_PER_DEPARTMENT = 12
ID_PREFIX = {"hr": "HR", "it": "IT", "billing": "BIL", "shipping": "SHP"}


def faq_files(faq_dir: Path) -> list[Path]:
    return [faq_dir / f"{d}.json" for d in SUPPORTED_DEPARTMENTS]


def load_raw(faq_dir: Path) -> list[dict]:
    rows: list[dict] = []
    for f in faq_files(faq_dir):
        rows.extend(json.loads(f.read_text(encoding="utf-8")))
    return rows


def load_faqs(faq_dir: Path) -> list[FAQ]:
    return [FAQ.model_validate(r) for r in load_raw(faq_dir)]


def dataset_hash(faq_dir: Path) -> str:
    """SHA-256 over the canonical JSON of all FAQ records (order-independent)."""
    rows = sorted(load_raw(faq_dir), key=lambda r: r["id"])
    blob = json.dumps(rows, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def parse_policy_sections(policy_sheet: Path) -> dict[str, str]:
    """Return {section_id: section_text} for headings like '### BIL-P4 Refund timelines'."""
    text = policy_sheet.read_text(encoding="utf-8")
    sections: dict[str, str] = {}
    parts = re.split(r"^### ", text, flags=re.M)
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        sid = head.split()[0]
        body = body.split("\n---")[0].split("\n## ")[0]
        sections[sid] = head + "\n" + body
    return sections


def _norm_q(q: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", q.lower()).strip()


def _tokens(q: str) -> set[str]:
    stop = {"i", "my", "the", "a", "an", "do", "how", "what", "can", "is", "to", "for", "of", "and", "in", "on", "me", "it"}
    return {t for t in _norm_q(q).split() if t not in stop}


def validate_dataset(faq_dir: Path, policy_sheet: Path) -> dict:
    """Run every dataset check. Returns a report dict; report['ok'] is False on any error."""
    errors: list[str] = []
    warnings: list[str] = []
    raw = load_raw(faq_dir)
    faqs: list[FAQ] = []
    for r in raw:
        try:
            faqs.append(FAQ.model_validate(r))
        except ValidationError as e:
            errors.append(f"schema/missing field in {r.get('id', '?')}: {e.errors()[0]['msg']} at {e.errors()[0]['loc']}")

    # counts per department
    counts = Counter(f.department for f in faqs)
    for d in SUPPORTED_DEPARTMENTS:
        if counts.get(d, 0) != EXPECTED_PER_DEPARTMENT:
            errors.append(f"{d}: expected {EXPECTED_PER_DEPARTMENT} FAQs, found {counts.get(d, 0)}")
        if not 10 <= counts.get(d, 0) <= 15:
            errors.append(f"{d}: brief requires 10-15 pairs per department")

    # IDs: unique, prefix matches department, sequential
    ids = Counter(f.id for f in faqs)
    for i, c in ids.items():
        if c > 1:
            errors.append(f"duplicate id {i}")
    for f in faqs:
        if not f.id.startswith(ID_PREFIX[f.department] + "-"):
            errors.append(f"{f.id}: prefix does not match department {f.department}")
        if DEPARTMENT_AUDIENCE[f.department] != f.audience:
            errors.append(f"{f.id}: audience {f.audience} does not match department {f.department}")

    # duplicate / near-duplicate questions
    seen: dict[str, str] = {}
    for f in faqs:
        n = _norm_q(f.question)
        if n in seen:
            errors.append(f"duplicate question {f.id} == {seen[n]}")
        seen[n] = f.id
    for i, a in enumerate(faqs):
        for b in faqs[i + 1 :]:
            ta, tb = _tokens(a.question), _tokens(b.question)
            if ta and tb and len(ta & tb) / len(ta | tb) >= 0.8:
                warnings.append(f"near-duplicate questions {a.id} ~ {b.id}")

    # policy references exist + numeric consistency with the cited policy text
    sections = parse_policy_sections(policy_sheet)
    numeric_checked = 0
    for f in faqs:
        cited_text = ""
        for ref in f.policy_ref:
            if ref not in sections:
                errors.append(f"{f.id}: unknown policy_ref {ref}")
            else:
                cited_text += sections[ref]
        missing = extract_numbers(f.answer) - extract_numbers(cited_text)
        numeric_checked += 1
        if missing:
            errors.append(f"{f.id}: numbers {sorted(missing)} not found in cited policy {f.policy_ref} (possible conflict)")

    versions = {f.dataset_version for f in faqs}
    if len(versions) != 1:
        errors.append(f"mixed dataset_version values {versions}")

    uncovered = sorted(set(sections) - {r for f in faqs for r in f.policy_ref})
    return {
        "ok": not errors,
        "total_faqs": len(faqs),
        "per_department": dict(counts),
        "errors": errors,
        "warnings": warnings,
        "numeric_consistency_checked": numeric_checked,
        "policy_sections": len(sections),
        "policy_sections_without_faq": uncovered,
        "dataset_sha256": dataset_hash(faq_dir) if not errors else None,
    }
