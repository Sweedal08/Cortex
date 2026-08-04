"""End-to-end pipeline tests.

These exercise the real ingestion -> retrieval -> synthesis chain with only the
external network calls (NVIDIA API) mocked, so the SQLite/vector engine and the
agent orchestration run for real.
"""

import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)

DIM = 2048


def _fake_embed(texts, input_type="passage"):
    """Deterministic 2048-dim vectors so sqlite-vec distance is stable."""
    return [[1.0] * DIM for _ in texts]


def _fake_stream(**kwargs):
    for token in ["The ", "answer ", "is grounded ", "in source ", "[1]", "."]:
        yield token


def _fake_stream_cite_only(**kwargs):
    yield "Compare [1] and [2]."


def _seed_ready_source(db, project_id, source_id="s", title="Doc"):
    db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES (?, ?, 'text', ?, 'ready', 1)",
        (source_id, project_id, title),
    )
    db.commit()


def _seed_chunks_with_vectors(db, project_id, source_id, texts):
    cur = db.cursor()
    for i, text in enumerate(texts):
        cur.execute(
            "INSERT INTO chunks (source_id, project_id, chunk_index, content) "
            "VALUES (?, ?, ?, ?)",
            (source_id, project_id, i, text),
        )
        chunk_id = cur.lastrowid
        import struct

        blob = struct.pack(f"<{DIM}f", *([1.0] * DIM))
        cur.execute("INSERT INTO vec_chunks (embedding) VALUES (?)", (blob,))
        vec_id = cur.lastrowid
        cur.execute("UPDATE chunks SET vector_rowid = ? WHERE id = ?", (vec_id, chunk_id))
    db.commit()


# --- upload -> ingest ------------------------------------------------------ #
def test_upload_text_pipeline_chunks_and_vectors(tmp_db, tmp_path, monkeypatch):
    monkeypatch.setattr("app.UPLOADS_DIR", tmp_path / "uploads")
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]

    f = tmp_path / "doc.txt"
    f.write_text("The quick brown fox jumps over the lazy dog. " * 8, encoding="utf-8")
    with patch("ingest.embed_texts", side_effect=_fake_embed):
        r = client.post(
            "/api/sources",
            data={"projectId": pid},
            files={"file": ("doc.txt", f.read_bytes(), "text/plain")},
        )

    assert r.status_code == 200
    body = r.json()
    assert body["source"]["status"] == "ready"
    assert body["chunks"] >= 1

    n_chunks = tmp_db.execute(
        "SELECT COUNT(*) AS c FROM chunks WHERE project_id = ?", (pid,)
    ).fetchone()["c"]
    assert n_chunks == body["chunks"]
    n_vec = tmp_db.execute("SELECT COUNT(*) AS c FROM vec_chunks").fetchone()["c"]
    assert n_vec == n_chunks
    n_linked = tmp_db.execute(
        "SELECT COUNT(*) AS c FROM chunks WHERE project_id = ? AND vector_rowid IS NOT NULL",
        (pid,),
    ).fetchone()["c"]
    assert n_linked == n_chunks


def test_upload_url_pipeline(tmp_db, monkeypatch):
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]
    with (
        patch(
            "app.fetch_url_content",
            return_value={
                "title": "Article",
                "text": "Remote article body with useful facts. " * 6,
                "final_url": "https://example.com/article",
            },
        ),
        patch("ingest.embed_texts", side_effect=_fake_embed),
    ):
        r = client.post(
            "/api/sources", json={"projectId": pid, "url": "https://example.com/article"}
        )
    assert r.status_code == 200
    body = r.json()
    assert body["source"]["status"] == "ready"
    assert body["chunks"] >= 1


# --- full chat through real orchestration --------------------------------- #
def test_chat_end_to_end_persists_message(tmp_db):
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]
    _seed_ready_source(tmp_db, pid)
    _seed_chunks_with_vectors(
        tmp_db,
        pid,
        "s",
        ["The quick brown fox jumps over the lazy dog."],
    )

    with (
        patch("agents.retrieval.embed_texts", side_effect=_fake_embed),
        patch("agents.synthesize.stream_chat", side_effect=_fake_stream),
    ):
        r = client.post(
            "/api/chat",
            json={"projectId": pid, "question": "What jumps?", "selectedSourceIds": ["s"], "history": []},
        )

    assert r.status_code == 200
    assert '"type": "token"' in r.text
    assert '"type": "done"' in r.text
    assert "answer is grounded" in r.text

    rows = tmp_db.execute(
        "SELECT role, content FROM messages WHERE project_id = ? ORDER BY created_at", (pid,)
    ).fetchall()
    assert [row["role"] for row in rows] == ["user", "assistant"]
    assert rows[-1]["content"] == "The answer is grounded in source [1]."


def test_chat_uses_server_rendered_citations(tmp_db):
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]
    _seed_ready_source(tmp_db, pid, "a", "Alpha")
    _seed_ready_source(tmp_db, pid, "b", "Beta")
    _seed_chunks_with_vectors(tmp_db, pid, "a", ["Alpha facts here."])
    _seed_chunks_with_vectors(tmp_db, pid, "b", ["Beta facts here."])

    with (
        patch("agents.retrieval.embed_texts", side_effect=_fake_embed),
        patch("agents.synthesize.stream_chat", side_effect=_fake_stream_cite_only),
    ):
        r = client.post(
            "/api/chat",
            json={"projectId": pid, "question": "Compare.", "selectedSourceIds": ["a", "b"], "history": []},
        )

    assert r.status_code == 200
    assert '"citations"' in r.text
    rows = tmp_db.execute(
        "SELECT content, citations FROM messages WHERE project_id = ? AND role = 'assistant'",
        (pid,),
    ).fetchall()
    assert rows[0]["citations"]
    cites = json.loads(rows[0]["citations"])
    assert sorted(c["source_id"] for c in cites) == ["a", "b"]
    assert [c["label"] for c in cites] == [1, 2]


def test_chat_with_no_ready_sources_yields_error(tmp_db):
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]
    _seed_ready_source(tmp_db, pid, "s", "Pending")
    tmp_db.execute("UPDATE sources SET status = 'processing' WHERE id = 's'")
    tmp_db.commit()

    r = client.post(
        "/api/chat",
        json={"projectId": pid, "question": "Hi", "selectedSourceIds": [], "history": []},
    )
    assert r.status_code == 200
    assert '"type": "error"' in r.text


def test_upload_then_chat_grounded_answer(tmp_db, tmp_path, monkeypatch):
    monkeypatch.setattr("app.UPLOADS_DIR", tmp_path / "uploads")
    r = client.post("/api/projects", json={"name": "E2E"})
    pid = r.json()["project"]["id"]

    f = tmp_path / "fact.txt"
    f.write_text("The Eiffel Tower is in Paris, France. " * 6, encoding="utf-8")
    with patch("ingest.embed_texts", side_effect=_fake_embed):
        r = client.post(
            "/api/sources",
            data={"projectId": pid},
            files={"file": ("fact.txt", f.read_bytes(), "text/plain")},
        )
    assert r.status_code == 200
    src = r.json()["source"]

    with (
        patch("agents.retrieval.embed_texts", side_effect=_fake_embed),
        patch("agents.synthesize.stream_chat", side_effect=_fake_stream),
    ):
        r = client.post(
            "/api/chat",
            json={"projectId": pid, "question": "Where is the tower?", "selectedSourceIds": [src["id"]], "history": []},
        )
    assert r.status_code == 200
    assert '"type": "done"' in r.text
    assert src["id"] in r.text
