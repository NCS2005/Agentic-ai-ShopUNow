import json

from shopunow.dataset import dataset_hash, load_faqs, validate_dataset


def test_dataset_is_valid(tmp_settings):
    r = validate_dataset(tmp_settings.faq_dir, tmp_settings.policy_sheet)
    assert r["ok"], r["errors"]
    assert r["total_faqs"] == 48
    assert r["per_department"] == {"hr": 12, "it": 12, "billing": 12, "shipping": 12}
    assert r["warnings"] == []


def test_ids_stable_and_unique(tmp_settings):
    ids = [f.id for f in load_faqs(tmp_settings.faq_dir)]
    assert len(ids) == len(set(ids)) == 48
    assert "BIL-07" in ids and "HR-06" in ids


def _edit(tmp_settings, dept, idx, **changes):
    p = tmp_settings.faq_dir / f"{dept}.json"
    rows = json.loads(p.read_text(encoding="utf-8"))
    rows[idx].update(changes)
    p.write_text(json.dumps(rows), encoding="utf-8")


def test_detects_conflicting_policy_number(tmp_settings):
    # BIL-07 says UPI refunds take 1-3 business days; inject a contradiction.
    _edit(tmp_settings, "billing", 6, answer="UPI refunds take 10 business days.")
    r = validate_dataset(tmp_settings.faq_dir, tmp_settings.policy_sheet)
    assert not r["ok"]
    assert any("BIL-07" in e and "10" in e for e in r["errors"])


def test_detects_duplicate_question(tmp_settings):
    _edit(tmp_settings, "shipping", 1, question="How can I track my order?")
    r = validate_dataset(tmp_settings.faq_dir, tmp_settings.policy_sheet)
    assert any("duplicate question" in e for e in r["errors"])


def test_detects_missing_field_and_bad_ref(tmp_settings):
    _edit(tmp_settings, "hr", 0, answer="")
    _edit(tmp_settings, "it", 0, policy_ref=["IT-P99"])
    r = validate_dataset(tmp_settings.faq_dir, tmp_settings.policy_sheet)
    assert any("HR-01" in e for e in r["errors"])
    assert any("IT-P99" in e for e in r["errors"])


def test_hash_changes_when_data_changes(tmp_settings):
    h1 = dataset_hash(tmp_settings.faq_dir)
    _edit(tmp_settings, "hr", 0, answer="Apply in PeoplePortal under Leave > Apply.")
    assert dataset_hash(tmp_settings.faq_dir) != h1
