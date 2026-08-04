"""Tests for ingest.process_source_text with mocked embeddings."""

from unittest.mock import patch

from ingest import process_source_text, set_source_error

TEXT = (
    "The first paragraph describes the background of the project and its goals. "
    "It gives enough context to make a useful chunk.\n\n"
    "The second paragraph adds more detail about the implementation approach "
    "and the expected outcomes.\n\n"
    "The third paragraph wraps up with limitations and next steps."
)


def _seed(db):
    db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'processing', 1)"
    )
    db.commit()


def _fake_embed(texts, input_type="passage"):
    return [[0.5] * 2048 for _ in texts]


def test_process_source_text_marks_ready(tmp_db):
    _seed(tmp_db)
    with patch("ingest.embed_texts", side_effect=_fake_embed) as m:
        res = process_source_text("s", "p", TEXT)
    assert res["chunks"] >= 1
    assert m.called
    row = tmp_db.execute("SELECT status FROM sources WHERE id = 's'").fetchone()
    assert row["status"] == "ready"


def test_process_source_text_inserts_matching_rows(tmp_db):
    _seed(tmp_db)
    with patch("ingest.embed_texts", side_effect=_fake_embed):
        res = process_source_text("s", "p", TEXT)
    n_chunks = tmp_db.execute(
        "SELECT COUNT(*) AS c FROM chunks WHERE source_id = 's'"
    ).fetchone()["c"]
    n_vec = tmp_db.execute("SELECT COUNT(*) AS c FROM vec_chunks").fetchone()["c"]
    assert n_chunks == res["chunks"]
    assert n_vec == n_chunks


def test_process_source_text_empty_raises(tmp_db):
    _seed(tmp_db)
    with patch("ingest.embed_texts", side_effect=_fake_embed):
        try:
            process_source_text("s", "p", "  \n\n  ")
            assert False, "expected RuntimeError"
        except RuntimeError:
            pass


def test_set_source_error(tmp_db):
    _seed(tmp_db)
    set_source_error("s", "boom: something went wrong")
    row = tmp_db.execute("SELECT status, error FROM sources WHERE id = 's'").fetchone()
    assert row["status"] == "error"
    assert row["error"] == "boom: something went wrong"
