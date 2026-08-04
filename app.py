"""Cortex — FastAPI app: pages + API routes (mirrors the old Next.js API routes)."""

import asyncio
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from agents.orchestrator import run_agent, save_message
from db import UPLOADS_DIR, get_db
from ids import new_id, now
from ingest import process_source_text, set_source_error
from parsers.docx import parse_docx
from parsers.pdf import parse_pdf
from parsers.url import fetch_url_content
from render import render_markdown
from vector import delete_chunks_for_source, keyword_search

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Cortex")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

TEXT_EXTS = {
    ".txt",
    ".md",
    ".csv",
    ".html",
    ".htm",
    ".json",
    ".xml",
    ".log",
    ".py",
    ".js",
    ".ts",
}
SUPPORTED_LABEL = "Supported formats: PDF, DOCX, TXT, MD, CSV, HTML, and other text files."


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _parse_meta(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return None


def _parse_citations(raw):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return None


def _get_source(source_id: str) -> dict:
    db = get_db()
    row = db.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    if row is None:
        raise RuntimeError("Source not found.")
    src = dict(row)
    src["meta"] = _parse_meta(src.get("meta"))
    src["created_at"] = int(src.get("created_at") or 0)
    src["status"] = src.get("status") or "processing"
    return src


def _validate_url(raw: str):
    try:
        parsed = urlparse(raw)
    except ValueError:
        raise ValueError("bad url")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("bad url")
    return parsed


def _project_list() -> list[dict]:
    db = get_db()
    rows = db.execute(
        """SELECT p.*,
                  (SELECT COUNT(*) FROM sources s WHERE s.project_id = p.id) AS source_count,
                  (SELECT COUNT(*) FROM messages m WHERE m.project_id = p.id AND m.role = 'user') AS question_count
           FROM projects p
           ORDER BY p.updated_at DESC"""
    ).fetchall()
    projects = []
    for r in rows:
        projects.append(
            {
                "id": r["id"],
                "name": r["name"],
                "created_at": int(r["created_at"] or 0),
                "updated_at": int(r["updated_at"] or 0),
                "source_count": int(r["source_count"] or 0),
                "question_count": int(r["question_count"] or 0),
            }
        )
    return projects


# --------------------------------------------------------------------------- #
# pages
# --------------------------------------------------------------------------- #
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    projects = _project_list()
    return templates.TemplateResponse(
        request, "projects.html", {"projects": projects, "data": projects}
    )


@app.get("/project/{project_id}")
async def project_page(request: Request, project_id: str):
    db = get_db()
    row = db.execute("SELECT id, name FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    project = {"id": row["id"], "name": row["name"]}

    sources = []
    for r in db.execute(
        "SELECT * FROM sources WHERE project_id = ? ORDER BY created_at ASC", (project_id,)
    ).fetchall():
        src = dict(r)
        src["meta"] = _parse_meta(src.get("meta"))
        src["created_at"] = int(src.get("created_at") or 0)
        src["status"] = src.get("status") or "processing"
        sources.append(src)

    messages = []
    for r in db.execute(
        "SELECT * FROM messages WHERE project_id = ? ORDER BY created_at ASC", (project_id,)
    ).fetchall():
        msg = dict(r)
        msg["citations"] = _parse_citations(msg.get("citations"))
        msg["created_at"] = int(msg.get("created_at") or 0)
        if msg.get("role") == "assistant":
            msg["rendered"] = render_markdown(
                msg.get("content") or "", msg.get("citations") or []
            )
        messages.append(msg)

    data = {"project": project, "sources": sources, "messages": messages}
    return templates.TemplateResponse(
        request,
        "workspace.html",
        {"project": project, "sources": sources, "messages": messages, "data": data},
    )


# --------------------------------------------------------------------------- #
# project CRUD
# --------------------------------------------------------------------------- #
class ProjectIn(BaseModel):
    name: str


@app.post("/api/projects")
def create_project(body: ProjectIn):
    name = (body.name or "").strip()[:80]
    if not name:
        return JSONResponse({"error": "Project name is required."}, status_code=400)
    db = get_db()
    pid = new_id()
    t = now()
    db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (pid, name, t, t),
    )
    db.commit()
    return {
        "project": {
            "id": pid,
            "name": name,
            "created_at": t,
            "updated_at": t,
            "source_count": 0,
            "question_count": 0,
        }
    }


@app.patch("/api/projects/{project_id}")
def rename_project(project_id: str, body: ProjectIn):
    name = (body.name or "").strip()[:80]
    if not name:
        return JSONResponse({"error": "Project name is required."}, status_code=400)
    db = get_db()
    existing = db.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not existing:
        return JSONResponse({"error": "Project not found."}, status_code=404)
    t = now()
    db.execute("UPDATE projects SET name = ?, updated_at = ? WHERE id = ?", (name, t, project_id))
    db.commit()
    return {"project": {"id": project_id, "name": name, "updated_at": t}}


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str):
    db = get_db()
    rows = db.execute(
        "SELECT id, meta FROM sources WHERE project_id = ?", (project_id,)
    ).fetchall()
    source_rows = [dict(r) for r in rows]
    for s in source_rows:
        delete_chunks_for_source(s["id"])
    db.execute("DELETE FROM sources WHERE project_id = ?", (project_id,))
    db.execute("DELETE FROM messages WHERE project_id = ?", (project_id,))
    db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    db.commit()

    for s in source_rows:
        meta = _parse_meta(s.get("meta"))
        if meta and meta.get("file"):
            p = UPLOADS_DIR / os.path.basename(meta["file"])
            if p.exists():
                p.unlink(missing_ok=True)
    return {"ok": True}


# --------------------------------------------------------------------------- #
# sources
# --------------------------------------------------------------------------- #
@app.post("/api/sources")
async def add_source(request: Request):
    db = get_db()
    content_type = request.headers.get("content-type", "")
    try:
        if "multipart/form-data" in content_type:
            form = await request.form()
            project_id = (form.get("projectId") or "").strip()
            upload = form.get("file")
            if not project_id:
                return JSONResponse({"error": "Project ID is required."}, status_code=400)
            if upload is None or not getattr(upload, "filename", None):
                return JSONResponse({"error": "No file uploaded."}, status_code=400)

            filename = upload.filename or ""
            ext = os.path.splitext(filename)[1].lower()
            is_pdf = upload.content_type == "application/pdf" or ext == ".pdf"
            is_docx = (
                upload.content_type
                == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                or ext == ".docx"
            )
            is_text = ext in TEXT_EXTS
            if not (is_pdf or is_docx or is_text):
                return JSONResponse({"error": SUPPORTED_LABEL}, status_code=400)

            safe_name = re.sub(r"[^\w.\- ]+", "", os.path.basename(filename))[:120]
            title = safe_name or f"Document{ext}"

            existing = db.execute(
                "SELECT id, status FROM sources WHERE project_id = ? AND title = ?",
                (project_id, title),
            ).fetchone()
            if existing:
                if existing["status"] == "ready":
                    return JSONResponse(
                        {"error": f'"{title}" is already in this project.', "sourceId": existing["id"]},
                        status_code=409,
                    )
                if existing["status"] == "processing":
                    return JSONResponse(
                        {"error": f'"{title}" is still being processed.'}, status_code=409
                    )

            source_id = new_id()
            stored_ext = ".pdf" if is_pdf else (".docx" if is_docx else ext)
            stored_name = f"{source_id}{stored_ext}"
            store_path = UPLOADS_DIR / stored_name
            data = await upload.read()
            store_path.write_bytes(data)

            file_type = "pdf" if is_pdf else ("docx" if is_docx else "text")
            db.execute(
                "INSERT INTO sources (id, project_id, type, title, meta, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'processing', ?)",
                (
                    source_id,
                    project_id,
                    file_type,
                    title,
                    json.dumps({"file": stored_name, "size": len(data), "ext": ext}),
                    now(),
                ),
            )
            db.commit()

            try:
                if is_pdf:
                    pdf_result = parse_pdf(data)
                    text = pdf_result["text"]
                    pages = pdf_result["pages"]
                elif is_docx:
                    docx_result = parse_docx(data)
                    text = docx_result["text"]
                    pages = docx_result["pages"]
                else:
                    text = data.decode("utf-8", errors="replace")
                    pages = 1

                if not text.strip():
                    raise RuntimeError("No text content could be extracted from this file.")

                res = process_source_text(source_id, project_id, text)
                source = _get_source(source_id)
                return {"source": source, "pages": pages, "chunks": res["chunks"]}
            except Exception as e:
                set_source_error(source_id, str(e))
                source = _get_source(source_id)
                return JSONResponse({"error": str(e), "source": source}, status_code=422)

        # JSON: add a URL source
        body = await request.json()
        project_id = (body.get("projectId") or "").strip()
        url = (body.get("url") or "").strip()
        if not project_id:
            return JSONResponse({"error": "Project ID is required."}, status_code=400)
        try:
            parsed = _validate_url(url)
        except ValueError:
            return JSONResponse(
                {"error": "Please enter a valid http(s) URL."}, status_code=400
            )

        requested_url = parsed.geturl()

        for r in db.execute(
            "SELECT id, status, meta FROM sources WHERE project_id = ? AND type = 'url'",
            (project_id,),
        ).fetchall():
            m = _parse_meta(r["meta"])
            if m and requested_url in (m.get("url"), m.get("requested")):
                if r["status"] == "ready":
                    return JSONResponse(
                        {"error": "This URL is already in this project.", "sourceId": r["id"]},
                        status_code=409,
                    )
                if r["status"] == "processing":
                    return JSONResponse(
                        {"error": "This URL is still being processed."}, status_code=409
                    )
                break

        source_id = new_id()
        db.execute(
            "INSERT INTO sources (id, project_id, type, title, meta, status, created_at) "
            "VALUES (?, ?, 'url', ?, ?, 'processing', ?)",
            (
                source_id,
                project_id,
                parsed.hostname or "web",
                json.dumps({"url": parsed.geturl()}),
                now(),
            ),
        )
        db.commit()

        try:
            result = fetch_url_content(parsed.geturl())
            res = process_source_text(source_id, project_id, result["text"])
            db.execute(
                "UPDATE sources SET title = ?, meta = ? WHERE id = ?",
                (
                    result["title"],
                    json.dumps({"url": result["final_url"], "requested": requested_url}),
                    source_id,
                ),
            )
            db.commit()
            source = _get_source(source_id)
            return {"source": source, "chunks": res["chunks"]}
        except Exception as e:
            set_source_error(source_id, str(e))
            source = _get_source(source_id)
            return JSONResponse({"error": str(e), "source": source}, status_code=422)

    except Exception as e:
        return JSONResponse({"error": str(e) or "Something went wrong."}, status_code=500)


@app.delete("/api/sources/{source_id}")
def delete_source(source_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM sources WHERE id = ?", (source_id,)).fetchone()
    if row is None:
        return JSONResponse({"error": "Source not found."}, status_code=404)

    delete_chunks_for_source(source_id)
    db.execute("DELETE FROM sources WHERE id = ?", (source_id,))
    db.commit()

    meta = _parse_meta(row["meta"])
    if meta and meta.get("file"):
        p = UPLOADS_DIR / os.path.basename(meta["file"])
        if p.exists():
            p.unlink(missing_ok=True)
    return {"ok": True}


# --------------------------------------------------------------------------- #
# search
# --------------------------------------------------------------------------- #
@app.get("/api/search")
def search(projectId: str = "", q: str = ""):
    project_id = projectId.strip()
    q = q.strip()
    if not project_id or len(q) < 2:
        return {"results": []}
    db = get_db()
    title_by_id: dict[str, str] = {}
    for r in db.execute("SELECT id, title FROM sources WHERE project_id = ?", (project_id,)).fetchall():
        title_by_id[r["id"]] = r["title"]
    hits = keyword_search(project_id, q)
    results = [
        {**h, "title": title_by_id.get(h["sourceId"], "Document")} for h in hits
    ]
    return {"results": results}


# --------------------------------------------------------------------------- #
# chat (SSE)
# --------------------------------------------------------------------------- #
@app.post("/api/chat")
async def chat(request: Request):
    try:
        body = await request.json()
    except Exception:
        body = {}

    project_id = str(body.get("projectId") or "")
    question = str(body.get("question") or "").strip()
    raw_selected = body.get("selectedSourceIds") or []
    selected = [str(s) for s in raw_selected if isinstance(s, (str, int))]
    raw_history = body.get("history") or []
    history = []
    if isinstance(raw_history, list):
        for m in raw_history:
            if isinstance(m, dict):
                history.append({"role": str(m.get("role")), "content": str(m.get("content"))})

    db = get_db()
    project = db.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not project:
        return JSONResponse({"error": "Project not found."}, status_code=404)
    if not question:
        return JSONResponse({"error": "Question is required."}, status_code=400)

    save_message(project_id, "user", question)

    async def event_stream():
        try:
            async for event in run_agent(
                project_id=project_id,
                question=question,
                selected_source_ids=selected,
                history=history,
            ):
                yield f"data: {json.dumps(event)}\n\n"
                if event["type"] == "done":
                    save_message(
                        project_id,
                        "assistant",
                        event["content"],
                        event["citations"],
                    )
                await asyncio.sleep(0)
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
