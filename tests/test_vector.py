"""Tests for vector.keyword_search, search_chunks, and delete_chunks_for_source."""

import struct

from vector import delete_chunks_for_source, keyword_search, search_chunks

DIM = 2048


def _seed(db):
    db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'ready', 1)"
    )
    db.execute(
        "INSERT INTO chunks (id, source_id, project_id, chunk_index, content) "
        "VALUES (1, 's', 'p', 0, 'The quick brown fox jumps over the lazy dog.')"
    )
    db.execute(
        "INSERT INTO chunks (id, source_id, project_id, chunk_index, content) "
        "VALUES (2, 's', 'p', 1, 'Completely unrelated sentence about the weather today.')"
    )
    db.commit()


def _vec(seed_value):
    return struct.pack(f"<{DIM}f", *([seed_value] * DIM))


def _query(seed_value):
    return [seed_value] * DIM


def _seed_vectors(db):
    _seed(db)
    db.execute("INSERT INTO vec_chunks (embedding) VALUES (?)", (_vec(1.0),))
    v1 = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute("INSERT INTO vec_chunks (embedding) VALUES (?)", (_vec(2.0),))
    v2 = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    db.execute("UPDATE chunks SET vector_rowid = ? WHERE id = 1", (v1,))
    db.execute("UPDATE chunks SET vector_rowid = ? WHERE id = 2", (v2,))
    db.commit()


def test_keyword_search_finds_match(tmp_db):
    _seed(tmp_db)
    hits = keyword_search("p", "brown fox")
    assert len(hits) == 1
    assert hits[0]["sourceId"] == "s"
    assert "quick brown fox" in hits[0]["content"]


def test_keyword_search_no_match(tmp_db):
    _seed(tmp_db)
    assert keyword_search("p", "zzzqqq") == []


def test_keyword_search_scoped_to_project(tmp_db):
    _seed(tmp_db)
    assert keyword_search("other-project", "brown fox") == []


def test_search_chunks_round_trip(tmp_db):
    _seed_vectors(tmp_db)
    hits = search_chunks(project_id="p", query=_query(1.0), k=4)
    assert len(hits) >= 1
    assert hits[0]["sourceId"] == "s"
    assert hits[0]["chunkIndex"] == 0
    assert "brown fox" in hits[0]["content"]
    assert hits[0]["projectId"] == "p"


def test_search_chunks_respects_source_filter(tmp_db):
    _seed_vectors(tmp_db)
    hits = search_chunks(project_id="p", query=_query(1.0), source_ids=["other-source"], k=4)
    assert hits == []


def test_delete_chunks_for_source(tmp_db):
    _seed_vectors(tmp_db)
    delete_chunks_for_source("s")
    n = tmp_db.execute("SELECT COUNT(*) AS c FROM chunks").fetchone()["c"]
    assert n == 0
    n_vec = tmp_db.execute("SELECT COUNT(*) AS c FROM vec_chunks").fetchone()["c"]
    assert n_vec == 0
