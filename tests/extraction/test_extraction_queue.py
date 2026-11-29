"""Queue, records, segments, dedupe and curation (fictional fixtures)."""

from __future__ import annotations

import copy
import json
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from extraction import full_queue
from extraction.curation import assert_items, policy, reason
from extraction.dedupe import prepare as dedupe_prepare
from extraction.dedupe import reconcile
from extraction.full_queue import dispatch
from extraction.records import digest, record, should_skip, validate_tags
from extraction.segments import LIMIT, parts

SCHEMA = (
    "CREATE TABLE records(id TEXT PRIMARY KEY,payload TEXT,hash TEXT,"
    "status TEXT,operation_id TEXT,error TEXT);"
    "CREATE TABLE operations(id TEXT PRIMARY KEY,status TEXT,count INTEGER);"
)


@pytest.fixture
def db():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    yield c
    c.close()


def add(c, rid, content, status="queued", op=None, metadata=None):
    payload = {
        "document_id": rid,
        "content": content,
        "metadata": metadata or {},
        "context": "test",
    }
    c.execute(
        "INSERT INTO records VALUES(?,?,?,?,?,NULL)",
        (rid, json.dumps(payload), "hash", status, op),
    )
    c.commit()


def status_of(c, rid):
    return c.execute("select status from records where id=?", (rid,)).fetchone()[0]


# --- records ---------------------------------------------------------------

def test_unknown_namespace_rejected():
    with pytest.raises(ValueError):
        validate_tags(["made_up:value"])
    with pytest.raises(ValueError):
        validate_tags(["kind:  "])


def test_record_never_promotes_review_or_defaults_dates():
    r = record("DOC-1", "registry", "text", {"review": "required"}, {}, [])
    assert "review:required" in r["tags"]
    assert "review:verified" not in r["tags"]
    assert r["timestamp"] == "unset"
    assert r["resolve_entities"] is False


def test_number_roles_are_explicit():
    r = record("DOC-1", "registry", "text", {"submission": "555000111"}, {}, [])
    assert "submission:555000111" in r["tags"]
    assert not any(t.startswith("own_number:") for t in r["tags"])


def test_collection_tag_is_configurable(monkeypatch):
    monkeypatch.setenv("GTA_COLLECTION_TAG", "my-cases")
    assert "collection:my-cases" in record("DOC-1", "source", "t", {}, {}, [])["tags"]


def test_ids_separate_source_and_registry():
    a = record("DOC-1", "source", "text", {}, {}, [])
    b = record("DOC-1", "registry", "text", {}, {}, [])
    assert a["document_id"] != b["document_id"]


def test_repeat_skip_requires_verified_completion():
    assert not should_skip({"hash": "a", "status": "submitted"}, "a")
    assert should_skip({"hash": "a", "status": "completed"}, "a")
    assert not should_skip({"hash": "a", "status": "completed"}, "b")


# --- dispatch --------------------------------------------------------------

def add_numbered(c, start, count, status, op=None):
    for n in range(start, start + count):
        c.execute(
            "INSERT INTO records VALUES(?,?,?,?,?,NULL)",
            (str(n), json.dumps({"document_id": str(n), "content": "x"}), "h", status, op),
        )
    c.commit()


def test_last_batch_respects_capacity(db):
    add_numbered(db, 0, 61, "submitted")
    add_numbered(db, 61, 10, "queued")
    with patch("extraction.full_queue.api") as api:
        dispatch(db)
    assert len(api.call_args.args[2]["items"]) == 3
    count = db.execute("SELECT count(*) FROM records WHERE status='submitted'")
    assert count.fetchone()[0] == 64


def test_uncertain_batch_recovered_before_new_work(db):
    add_numbered(db, 0, 60, "submitted")
    add_numbered(db, 60, 4, "prepared", "same-operation")
    add_numbered(db, 64, 8, "queued")
    db.execute("INSERT INTO operations VALUES('same-operation','prepared',4)")
    db.commit()
    with patch("extraction.full_queue.api") as api:
        dispatch(db)
    assert api.call_count == 1
    assert api.call_args.args[2]["operation_id"] == "same-operation"


def test_lost_ack_keeps_operation_id_for_retry(db):
    add_numbered(db, 0, 8, "queued")
    with patch("extraction.full_queue.api", side_effect=TimeoutError):
        with pytest.raises(TimeoutError):
            dispatch(db)
    op = db.execute("SELECT id FROM operations").fetchone()[0]
    with patch("extraction.full_queue.api") as api:
        dispatch(db)
    assert api.call_args.args[2]["operation_id"] == op
    assert db.execute("SELECT count(*) FROM operations").fetchone()[0] == 1


def test_priority_changes_only_queued_order(db, tmp_path):
    add_numbered(db, 0, 63, "submitted")
    add_numbered(db, 63, 10, "queued")
    (tmp_path / "priority-records.json").write_text(json.dumps(["72"]))
    with patch("extraction.full_queue.api") as api:
        dispatch(db, tmp_path)
    assert [x["document_id"] for x in api.call_args.args[2]["items"]] == ["72"]
    assert status_of(db, "63") == "queued"


# --- curation --------------------------------------------------------------

@pytest.fixture
def work(tmp_path):
    rules = {
        "version": 1,
        "relations": {"REL-2030-000001": {"status": "rejected"}},
        "blocked_documents": ["DOC-2030-000002"],
    }
    (tmp_path / "curation-policy.json").write_text(json.dumps(rules))
    return tmp_path


def run_dispatch(db, work):
    with patch("extraction.full_queue.api") as api:
        dispatch(db, work)
    return api


def test_rejected_relation_is_held_but_unrelated_record_is_sent(db, work):
    add(db, "bad", "REL-2030-000001 responds_to")
    add(db, "good", "Complaint challenges an order")
    run_dispatch(db, work)
    assert status_of(db, "bad") == "review_hold"
    assert status_of(db, "good") == "submitted"
    payload = json.loads(db.execute("select payload from records where id='bad'").fetchone()[0])
    assert payload["content"] == "REL-2030-000001 responds_to"


def test_blocked_document_source_and_registry_copy_are_held(db, work):
    add(db, "DOC-2030-000002:source:abc", "Expert report")
    add(db, "WIKI-index:registry", "DOC-2030-000002 is a confirmed order")
    run_dispatch(db, work)
    assert status_of(db, "DOC-2030-000002:source:abc") == "review_hold"
    assert status_of(db, "WIKI-index:registry") == "review_hold"


def test_split_relation_id_cannot_escape_hold(db, work):
    add(db, "parent", "prefix\nREL-2030-000001 | wrong\nrest", "segmented")
    add(
        db, "parent:part:00002", "000001 | wrong",
        metadata={"parent_record_id": "parent", "character_start": "16", "character_end": "31"},
    )
    run_dispatch(db, work)
    assert status_of(db, "parent:part:00002") == "review_hold"


def test_reference_pair_without_relation_id_is_held(db, work):
    path = work / "curation-policy.json"
    rules = json.loads(path.read_text())
    rules["blocked_reference_pairs"] = [["DOC-A", "DOC-B"]]
    path.write_text(json.dumps(rules))
    add(db, "WIKI-copy:registry", "DOC-A responds to DOC-B")
    run_dispatch(db, work)
    assert status_of(db, "WIKI-copy:registry") == "review_hold"


def test_nul_content_and_metadata_are_held_without_blocking_neighbours(db, work):
    add(db, "bad", "Word header\x00\x00")
    add(db, "bad2", "Readable", metadata={"source_path": "folder\x00file"})
    add(db, "good", "Full readable text")
    api = run_dispatch(db, work)
    assert status_of(db, "bad") == status_of(db, "bad2") == "review_hold"
    assert [x["document_id"] for x in api.call_args.args[2]["items"]] == ["good"]


def test_office_owner_file_is_held_even_without_nuls(db, work):
    add(db, "DOC-1:source:abc", "Office User", metadata={"source_path": "raw/~$letter.md"})
    api = run_dispatch(db, work)
    api.assert_not_called()
    assert status_of(db, "DOC-1:source:abc") == "review_hold"


def test_prepared_rejected_batch_is_not_replayed(db, work):
    add(db, "bad", "REL-2030-000001", "prepared", "op")
    db.execute("insert into operations values('op','prepared',1)")
    db.commit()
    with patch("extraction.full_queue.api") as api:
        with pytest.raises(ValueError):
            dispatch(db, work)
    api.assert_not_called()


def test_blocked_record_and_its_segments_are_held_but_not_neighbours():
    rules = {"relations": {}, "blocked_documents": [], "blocked_records": ["DOC-9:source:wrong"]}
    for item in [
        {"document_id": "DOC-9:source:wrong"},
        {"document_id": "DOC-9:source:wrong:part:00001"},
        {"document_id": "other", "metadata": {"parent_record_id": "DOC-9:source:wrong"}},
    ]:
        assert reason(item, rules) is not None
    assert reason({"document_id": "DOC-9:source:wrong-neighbour"}, rules) is None


def test_invalid_policy_refuses_import(tmp_path):
    (tmp_path / "curation-policy.json").write_text(json.dumps({"version": 2}))
    with pytest.raises(ValueError, match="Invalid curation policy"):
        policy(tmp_path)


def test_policy_defaults_to_empty_without_configuration(monkeypatch):
    monkeypatch.delenv("GTA_VAULT_ROOT", raising=False)
    monkeypatch.delenv("GTA_EXTRACTION_WORK", raising=False)
    assert policy() == {"relations": {}, "blocked_documents": []}


def test_assert_items_raises_before_submission():
    rules = {"relations": {"REL-2030-000001": {}}, "blocked_documents": []}
    with pytest.raises(ValueError, match="Curation hold"):
        assert_items([{"document_id": "x", "content": "REL-2030-000001"}], rules)


# --- segments --------------------------------------------------------------

def test_segments_are_lossless_unicode_and_deterministic():
    item = record("DOC-1", "source", "Жалоба\n\nДата: 01.01.2030\n" * 2000,
                  {"review": "required"}, {}, [])
    result = parts(item)
    assert "".join(x["content"] for x in result) == item["content"]
    assert all(len(x["content"]) <= LIMIT for x in result)
    assert all(x["tags"] == item["tags"] for x in result)
    assert result == parts(item)
    assert len({x["document_id"] for x in result}) == len(result)
    assert all(x["metadata"]["parent_record_id"] == item["document_id"] for x in result)


# --- dedupe ----------------------------------------------------------------

@pytest.fixture
def dd():
    c = sqlite3.connect(":memory:")
    c.execute(
        "CREATE TABLE records(id TEXT PRIMARY KEY,payload TEXT,hash TEXT,"
        "status TEXT,operation_id TEXT,error TEXT)"
    )
    yield c
    c.close()


def dd_add(c, p):
    c.execute(
        "INSERT INTO records VALUES(?,?,?,?,NULL,NULL)",
        (p["document_id"], json.dumps(p), digest(p), "queued"),
    )
    c.commit()


def test_dedupe_preserves_sources_and_waits_for_completion(dd):
    p = record("DOC-1", "source", "Exact same text", {"review": "required"}, {"source_path": "a.pdf"}, [])
    q = copy.deepcopy(p)
    q["document_id"] += ":copy"
    q["metadata"]["source_path"] = "b.pdf"
    dd_add(dd, p)
    dd_add(dd, q)
    assert dedupe_prepare(dd, True)["safe_extra"] == 1
    canonical = json.loads(dd.execute("SELECT payload FROM records WHERE id=?", (p["document_id"],)).fetchone()[0])
    variants = json.loads(canonical["metadata"]["extraction_source_variants"])
    assert {v["metadata"]["source_path"] for v in variants} == {"a.pdf", "b.pdf"}
    reconcile(dd)
    assert dd.execute("SELECT status FROM records WHERE id=?", (q["document_id"],)).fetchone()[0] == "alias_wait"
    dd.execute("UPDATE records SET status='completed' WHERE id=?", (p["document_id"],))
    reconcile(dd)
    assert dd.execute("SELECT status FROM records WHERE id=?", (q["document_id"],)).fetchone()[0] == "alias_completed"
    assert dedupe_prepare(dd, True)["safe_extra"] == 0


@pytest.mark.parametrize(
    "first,second",
    [
        (("DOC-1", {"review": "required"}, {}), ("DOC-2", {"review": "required"}, {})),
        (("DOC-1", {"submission": "123"}, {}), ("DOC-1", {"own_number": "123"}, {})),
        (("DOC-1", {}, {"source_metadata": "reviewed"}), ("DOC-1", {}, {"source_metadata": "unreviewed"})),
    ],
)
def test_dedupe_never_merges_different_scope(dd, first, second):
    dd_add(dd, record(first[0], "source", "same text", first[1], first[2], [], ":a"))
    dd_add(dd, record(second[0], "source", "same text", second[1], second[2], [], ":b"))
    assert dedupe_prepare(dd, True)["safe_extra"] == 0


# --- prepare (vault Markdown -> queue) -------------------------------------

def fm(meta: dict, body: str) -> str:
    return "---\n" + yaml.safe_dump(meta, allow_unicode=True) + "---\n" + body


def build_vault(root: Path) -> None:
    snaps = root / "wiki" / "document-snapshots"
    snaps.mkdir(parents=True)
    (snaps / "DOC-2030-000001.md").write_text(
        fm(
            {
                "document_kind": "complaint",
                "document_date": "2030-02-31",
                "chain_ids": ["CHAIN-2030-000001", "not-a-chain"],
                "author_person": "unknown",
                "target_authority": "Fictional Authority",
            },
            "Fictional registry snapshot with enough text to be queued.",
        )
    )
    raw = root / "raw"
    raw.mkdir()
    body = "Fictional extracted complaint body that is long enough. " * 3
    for name in ("a.md", "b.md"):
        (raw / name).write_text(fm({"doc_id": "DOC-2030-000001"}, body))
    (raw / "stub.md").write_text(fm({"doc_id": "DOC-2030-000009"}, "tiny"))
    (root / "wiki" / "note.md").write_text("A plain wiki note long enough to be queued as is.")


def test_prepare_maps_markdown_and_keeps_empty_stubs_for_review(tmp_path):
    vault = tmp_path / "v"
    build_vault(vault)
    work = tmp_path / "w"
    report = full_queue.prepare(work, full_queue.export_markdown(vault))
    assert report["records_by_status"] == {"queued": 3}
    assert report["files_by_status"]["empty_or_metadata_only_review"] == 1
    c = full_queue.connect(work)
    rows = {r["id"]: json.loads(r["payload"]) for r in c.execute("select id,payload from records")}
    snapshot = rows["DOC-2030-000001:registry"]
    assert "review:required" in snapshot["tags"]
    assert "kind:complaint" in snapshot["tags"]
    assert "chain:CHAIN-2030-000001" in snapshot["tags"]
    assert not any(t.startswith(("author:", "document_date:")) for t in snapshot["tags"])
    assert snapshot["timestamp"] == "unset"
    sources = [r for rid, r in rows.items() if ":source:" in rid]
    assert len(sources) == 1  # exact duplicates share one record
    aliases = json.loads(sources[0]["metadata"]["source_aliases"])
    assert aliases == ["raw/a.md", "raw/b.md"]
    stub = c.execute("select record_id,status from files where path='raw/stub.md'").fetchone()
    assert tuple(stub) == (None, "empty_or_metadata_only_review")
    # Re-running does not duplicate anything.
    again = full_queue.prepare(work, full_queue.export_markdown(vault), c)
    assert again["records"] == 3


def test_export_skips_symlinks_and_non_markdown(tmp_path):
    vault = tmp_path / "v"
    (vault / "wiki").mkdir(parents=True)
    (vault / "wiki" / "ok.md").write_text("text")
    (vault / "wiki" / "data.csv").write_text("x")
    outside = tmp_path / "outside.md"
    outside.write_text("secret")
    (vault / "wiki" / "link.md").symlink_to(outside)
    export = full_queue.export_markdown(vault)
    assert [f["path"] for f in export["files"]] == ["wiki/ok.md"]
    assert export["skipped_symlinks"] == ["wiki/link.md"]


# --- feed (server calls are faked; no network) ------------------------------

def test_feed_runs_until_every_record_completes(tmp_path):
    work = tmp_path / "w"
    c = full_queue.connect(work)
    for n in range(3):
        item = record(f"DOC-{n}", "source", f"Fictional text {n}", {"review": "required"}, {}, [])
        c.execute(
            "INSERT INTO records VALUES(?,?,?,?,?,?)",
            (item["document_id"], json.dumps(item), digest(item), "queued", None, None),
        )
    c.commit()
    seen = []

    def fake_api(method, path, payload=None, timeout=90):
        seen.append((method, path))
        if method == "POST":
            return {}
        return {"status": "completed"}

    with patch("extraction.full_queue.api", fake_api):
        full_queue.feed(work, poll_seconds=0)
    counts = dict(c.execute("select status,count(*) from records group by status"))
    assert counts == {"completed": 3}
    assert all(path.startswith("/gta-law/") for _m, path in seen)


def test_failed_operation_waits_and_quota_waits_longer(tmp_path):
    c = full_queue.connect(tmp_path)
    c.execute("INSERT INTO operations VALUES('op1','submitted',1)")
    c.execute("INSERT INTO records VALUES('r1','{\"content\":\"x\"}','h','submitted','op1',NULL)")
    c.commit()
    full_queue._defer_failed(c, "op1", {"error_message": "429 usage_limit"})
    assert status_of(c, "r1") == "retry_wait"
    wait = c.execute("select next_retry,reason from retry_state").fetchone()
    assert wait["reason"] == "quota"


def test_oversized_timeout_is_repacked_not_retried(tmp_path):
    c = full_queue.connect(tmp_path)
    big = json.dumps({"content": "x" * 30000})
    c.execute("INSERT INTO operations VALUES('op2','submitted',1)")
    c.execute("INSERT INTO records VALUES('r2',?,'h','submitted','op2',NULL)", (big,))
    c.commit()
    full_queue._defer_failed(c, "op2", {"error_message": "wall-clock limit"})
    assert status_of(c, "r2") == "queued"
