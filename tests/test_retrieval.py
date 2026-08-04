"""Tests for agents.retrieval.retrieve_evidence."""

from collections import Counter
from unittest.mock import patch

from agents.retrieval import retrieve_evidence


def _seed(tmp_db):
    tmp_db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('a', 'p', 'text', 'Doc A', 'ready', 1)"
    )
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('b', 'p', 'text', 'Doc B', 'ready', 1)"
    )
    tmp_db.commit()


def _hits(n_a, n_b):
    return [
        {"chunkId": i, "sourceId": "a" if i < n_a else "b", "content": "Some relevant content."}
        for i in range(n_a + n_b)
    ]


def test_retrieve_evidence_caps_per_source(tmp_db):
    _seed(tmp_db)
    with (
        patch("agents.retrieval.embed_texts", return_value=[[0.0] * 2048]),
        patch("agents.retrieval.search_chunks", return_value=_hits(6, 6)),
    ):
        ev = retrieve_evidence(project_id="p", source_ids=["a", "b"], question="q", per_source=3)
    counts = Counter(e["source_id"] for e in ev)
    assert counts["a"] == 3
    assert counts["b"] == 3
    assert len(ev) <= 12
    assert all(e["kind"] == "source" for e in ev)


def test_retrieve_evidence_titles_from_db(tmp_db):
    _seed(tmp_db)
    with (
        patch("agents.retrieval.embed_texts", return_value=[[0.0] * 2048]),
        patch("agents.retrieval.search_chunks", return_value=_hits(1, 0)),
    ):
        ev = retrieve_evidence(project_id="p", source_ids=["a"], question="q", per_source=3)
    assert ev[0]["title"] == "Doc A"
    assert ev[0]["source_id"] == "a"


def test_retrieve_evidence_no_ready_sources_returns_empty(tmp_db):
    tmp_db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('c', 'p', 'text', 'Processing', 'processing', 1)"
    )
    tmp_db.commit()
    with patch("agents.retrieval.embed_texts", return_value=[[0.0] * 2048]):
        assert retrieve_evidence(project_id="p", source_ids=[], question="q") == []
