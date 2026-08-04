# Cortex — Python (FastAPI)

This project is a **Python/FastAPI** web app (Jinja2 templates + vanilla JS). There is **no Node.js/Next.js** here.

## Run
- `run.bat` (Windows) — creates a `.venv`, installs `requirements.txt`, and starts uvicorn on `http://localhost:3000`.
- Manual: `.venv\Scripts\python -m uvicorn app:app --reload --port 3000`

## Layout
- `app.py` — FastAPI routes (pages + `/api/*` endpoints, SSE chat)
- `config.py`, `db.py` (SQLite + sqlite-vec), `ids.py`, `nvidia.py`, `embed.py`, `chunk.py`, `ingest.py`, `vector.py`
- `parsers/` — pdf (pypdf), docx (python-docx), url (httpx + readability-lxml)
- `agents/` — classify · retrieval · synthesize · orchestrator
- `templates/` — Jinja2 templates; `static/` — `app.js` + `globals.css`
