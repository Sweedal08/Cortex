"""API endpoint tests via FastAPI TestClient (NVIDIA/network mocked)."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def _seed_project(tmp_db):
    tmp_db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    tmp_db.commit()


# --- pages ---------------------------------------------------------------- #
def test_index_page(tmp_db):
    r = client.get("/")
    assert r.status_code == 200
    assert "Cortex" in r.text


def test_project_page_404(tmp_db):
    assert client.get("/project/nope").status_code == 404


# --- project CRUD --------------------------------------------------------- #
def test_create_project(tmp_db):
    r = client.post("/api/projects", json={"name": "Test Project"})
    assert r.status_code == 200
    data = r.json()["project"]
    assert data["name"] == "Test Project"
    assert data["source_count"] == 0


def test_create_project_rejects_blank(tmp_db):
    assert client.post("/api/projects", json={"name": "   "}).status_code == 400


def test_rename_project(tmp_db):
    _seed_project(tmp_db)
    r = client.patch("/api/projects/p", json={"name": "Renamed"})
    assert r.status_code == 200
    assert r.json()["project"]["name"] == "Renamed"


def test_rename_project_rejects_blank(tmp_db):
    _seed_project(tmp_db)
    assert client.patch("/api/projects/p", json={"name": "   "}).status_code == 400


def test_rename_missing_project_404(tmp_db):
    assert client.patch("/api/projects/missing", json={"name": "X"}).status_code == 404


def test_delete_project(tmp_db):
    _seed_project(tmp_db)
    assert client.delete("/api/projects/p").status_code == 200
    assert client.get("/project/p").status_code == 404


# --- sources -------------------------------------------------------------- #
def test_add_url_source(tmp_db):
    _seed_project(tmp_db)
    with (
        patch("app.fetch_url_content", return_value={"title": "T", "text": "body", "final_url": "https://example.com/x"}),
        patch("app.process_source_text", return_value={"chunks": 1}),
    ):
        r = client.post("/api/sources", json={"projectId": "p", "url": "https://example.com/x"})
    assert r.status_code == 200
    assert r.json()["source"]["title"] == "T"


def test_add_url_duplicate_rejected(tmp_db):
    _seed_project(tmp_db)
    with (
        patch("app.fetch_url_content", return_value={"title": "T", "text": "body", "final_url": "https://example.com/x"}),
        patch("app.process_source_text", return_value={"chunks": 1}),
    ):
        first = client.post("/api/sources", json={"projectId": "p", "url": "https://example.com/x"})
        second = client.post("/api/sources", json={"projectId": "p", "url": "https://example.com/x"})
    assert first.status_code == 200
    assert second.status_code == 409


def test_add_url_bad_url(tmp_db):
    _seed_project(tmp_db)
    r = client.post("/api/sources", json={"projectId": "p", "url": "not-a-url"})
    assert r.status_code == 400


def test_add_file_source(tmp_db, tmp_path):
    _seed_project(tmp_db)
    f = tmp_path / "note.txt"
    f.write_text("Hello file content", encoding="utf-8")
    with patch("app.process_source_text", return_value={"chunks": 1}):
        r = client.post(
            "/api/sources",
            data={"projectId": "p"},
            files={"file": ("note.txt", f.read_bytes(), "text/plain")},
        )
    assert r.status_code == 200
    assert r.json()["source"]["title"] == "note.txt"


def test_add_file_rejects_unknown_ext(tmp_db, tmp_path):
    _seed_project(tmp_db)
    f = tmp_path / "virus.exe"
    f.write_bytes(b"MZ")
    r = client.post(
        "/api/sources",
        data={"projectId": "p"},
        files={"file": ("virus.exe", f.read_bytes(), "application/octet-stream")},
    )
    assert r.status_code == 400


def test_delete_source(tmp_db):
    _seed_project(tmp_db)
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'ready', 1)"
    )
    tmp_db.commit()
    assert client.delete("/api/sources/s").status_code == 200


def test_delete_missing_source_404(tmp_db):
    assert client.delete("/api/sources/nope").status_code == 404


# --- search --------------------------------------------------------------- #
def test_search_requires_short_query(tmp_db):
    assert client.get("/api/search", params={"projectId": "p", "q": "x"}).json()["results"] == []


def test_search_finds_keyword(tmp_db):
    _seed_project(tmp_db)
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'ready', 1)"
    )
    tmp_db.execute(
        "INSERT INTO chunks (id, source_id, project_id, chunk_index, content) "
        "VALUES (1, 's', 'p', 0, 'The quick brown fox jumps over the lazy dog.')"
    )
    tmp_db.commit()
    r = client.get("/api/search", params={"projectId": "p", "q": "brown fox"})
    assert r.status_code == 200
    assert r.json()["results"][0]["sourceId"] == "s"


# --- chat SSE ------------------------------------------------------------- #
def test_chat_sse_streams_events(tmp_db):
    _seed_project(tmp_db)
    tmp_db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'ready', 1)"
    )
    tmp_db.commit()

    async def fake_agent(**kwargs):
        yield {"type": "status", "message": "Working"}
        yield {"type": "done", "content": "Answer", "citations": [{"label": 1, "title": "Doc", "source_id": "s", "snippet": "x", "kind": "source"}], "mode": "grounded"}

    with patch("app.run_agent", side_effect=fake_agent):
        r = client.post("/api/chat", json={"projectId": "p", "question": "Q", "selectedSourceIds": ["s"], "history": []})
    assert r.status_code == 200
    assert '"type": "done"' in r.text
    assert "Answer" in r.text


def test_chat_requires_project(tmp_db):
    r = client.post("/api/chat", json={"projectId": "missing", "question": "Q", "selectedSourceIds": [], "history": []})
    assert r.status_code == 404


def test_chat_rejects_blank_question(tmp_db):
    _seed_project(tmp_db)
    r = client.post("/api/chat", json={"projectId": "p", "question": "   ", "selectedSourceIds": [], "history": []})
    assert r.status_code == 400


def test_project_page_renders_messages(tmp_db):
    _seed_project(tmp_db)
    tmp_db.execute(
        "INSERT INTO messages (id, project_id, role, content, citations, created_at) "
        "VALUES ('m1', 'p', 'user', 'hello', NULL, 1)"
    )
    tmp_db.execute(
        "INSERT INTO messages (id, project_id, role, content, citations, created_at) "
        "VALUES ('m2', 'p', 'assistant', '**bold** [1]', '[{\"label\":1,\"title\":\"Doc\",\"source_id\":\"s\",\"snippet\":\"x\",\"kind\":\"source\"}]', 2)"
    )
    tmp_db.commit()
    r = client.get("/project/p")
    assert r.status_code == 200
    assert "<strong>bold</strong>" in r.text
    assert "data-cite=\"1\"" in r.text
