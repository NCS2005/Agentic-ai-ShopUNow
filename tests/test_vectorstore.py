import json

import pytest

from shopunow.vectorstore import FAQStore, IndexNotReady

from .conftest import HashEmbedder


def test_rebuild_does_not_duplicate(tmp_settings):
    store = FAQStore(tmp_settings, HashEmbedder())
    first = store.build()
    second = store.build()
    assert first["count_after"] == second["count_after"] == 48
    assert second["new"] == 0 and second["updated"] == 48


def test_removed_faq_is_deleted_on_rebuild(tmp_settings):
    store = FAQStore(tmp_settings, HashEmbedder())
    store.build()
    p = tmp_settings.faq_dir / "hr.json"
    rows = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps(rows[:-1]), encoding="utf-8")  # drop HR-12
    stats = store.build()
    assert stats["removed"] == ["HR-12"] and stats["count_after"] == 47


def test_missing_index_reports_recovery_command(tmp_settings):
    with pytest.raises(IndexNotReady, match="build_index.py"):
        FAQStore(tmp_settings, HashEmbedder()).check_ready()


def test_stale_index_detected_after_data_edit(tmp_settings):
    store = FAQStore(tmp_settings, HashEmbedder())
    store.build()
    store.check_ready()
    p = tmp_settings.faq_dir / "billing.json"
    rows = json.loads(p.read_text(encoding="utf-8"))
    rows[0]["answer"] = rows[0]["answer"] + " "
    p.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(IndexNotReady, match="FAQ data changed"):
        store.check_ready()


def test_manifest_records_model_and_hash(built_store, tmp_settings):
    m = json.loads(tmp_settings.manifest_path.read_text())
    assert m["embedding_model"] == "test/hash-bow-384"
    assert len(m["dataset_sha256"]) == 64 and m["record_count"] == 48


@pytest.mark.parametrize("dept", ["hr", "it", "billing", "shipping"])
def test_filter_is_applied_inside_the_query(built_store, dept):
    res = built_store.search("refund payment password leave parcel", dept, ["customer", "employee"], k=3)
    assert len(res) == 3 and all(r.department == dept for r in res)
    assert built_store.last_where["$and"][0]["department"]["$eq"] == dept


def test_filter_then_rank_vs_rank_then_filter(built_store):
    """Global top-k followed by department filtering can leave too few (even zero) results;
    filtering inside the query always fills k from the right department."""
    q = "how long does a refund take to reach my account"
    global_top3 = built_store.search_global(q, 3)
    post_filtered = [r for r in global_top3 if r.department == "shipping"]
    pre_filtered = built_store.search(q, "shipping", ["customer"], 3)
    assert len(pre_filtered) == 3
    assert len(post_filtered) < 3
