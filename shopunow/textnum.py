"""Number extraction used for two consistency checks:

1. Dataset validation: every number in an FAQ answer must appear in the policy section(s) it cites.
2. Answer grounding: every number in a generated answer must appear in the FAQs it cites.

This catches the most damaging kind of hallucination in a policy bot - an invented time limit,
fee or amount - with ordinary code. It does NOT prove that every sentence is supported.
"""
from __future__ import annotations

import re

_ID_RE = re.compile(r"\b(?:HR|IT|BIL|SHP)-P?\d+\b")
_NUM_RE = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def extract_numbers(text: str) -> set[str]:
    text = _ID_RE.sub(" ", text)  # FAQ/policy IDs such as BIL-04 are not claims
    out = set()
    for m in _NUM_RE.findall(text):
        v = m.replace(",", "")
        if "." in v:
            v = v.rstrip("0").rstrip(".")
        out.add(v)
    return out
