# 🧠 Cortex — AI Research Workspace

A **NotebookLM-style AI research assistant** built on **Python + FastAPI** and NVIDIA NIM (build.nvidia.com). Upload PDFs and URLs, then ask grounded questions — every answer is streamed live and cited back to its source. A multi-agent engine routes your question, retrieves evidence, and compares sources automatically.

> Data lives **on your machine** in a single SQLite file (`data/cortex.db`). No accounts, no auth, no cloud. Close it and reopen it later — everything is still there.

---

## ✨ Features

- **Projects** — landing page where you create and name research workspaces
- **Upload sources** — drag-and-drop **PDFs** and paste **URLs** (auto-extracted via Readability)
- **Multi-select sources** — ask questions against only the sources you pick (or all)
- **Grounded answers with citations** — clickable `[1]`, `[2]` superscripts mapped to source cards
- **Agent engine** — automatically routes to:
  - **Grounded** — answer from your uploaded documents (vector RAG over `sqlite-vec`)
  - **Compare** — side-by-side comparison of 2+ sources with a verdict
- **Streaming chat** — token-by-token SSE with live agent status ("Searching your sources…")
- **Search your sources** — NotebookLM-style passage search inside a project
- **Filtered, beautiful answers** — markdown headings, tables, bold terms, inline citations

## 🚀 Quick start

```bash
# 1. Install dependencies (creates .venv + installs requirements.txt)
run.bat

# 2. Add your NVIDIA API key (free at https://build.nvidia.com)
#    -> edit .env and paste your nvapi-... key

# 3. Open
#    http://localhost:3000
```

Manual alternative:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app:app --reload --port 3000
```

Your key is read from `.env` (git-ignored). Uploaded files and the SQLite database are stored under `data/` (also git-ignored).

## ⚙️ Configuration

| Env var                 | Default                      | Description                          |
| ----------------------- | ---------------------------- | ------------------------------------ |
| `NVIDIA_API_KEY`        | *(required)*                 | Free key from build.nvidia.com       |
| `CHAT_MODEL`            | `nvidia/nemotron-3-super-120b-a12b` | Model used to write answers |
| `FAST_MODEL`            | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | Model used for routing |
| `EMBEDDING_MODEL`       | `nvidia/llama-nemotron-embed-1b-v2` | Embedding model (2048-d) |
| `EMBEDDING_DIM`         | `2048`                       | Vector dimension (match your model)  |
| `NVIDIA_BASE_URL`       | `https://integrate.api.nvidia.com/v1` | NVIDIA NIM API base |

## 🧱 How it works

```
PDF ──┐
      ├─► parse → chunk → embed (NVIDIA NIM) → SQLite + sqlite-vec
URL ──┘

Question ─► Classifier (agent) ─┬─ grounded → vector KNN over your sources
                                └─ compare  → per-source retrieval + synthesis

                                    └─► Streaming synthesizer → cited, formatted answer
```

- **Storage**: `sqlite3` + `sqlite-vec` (SQLite vector search) — projects, sources, chunks, vectors, and chat history all in one local DB.
- **Parsing**: `pypdf` for PDFs, `python-docx` for DOCX, `httpx` + `readability-lxml` for web pages.
- **Frontend**: Jinja2 templates + Tailwind + a small vanilla-JS file (`static/app.js`) that streams the SSE chat and renders cited markdown.
- **100% free**: every call goes to NVIDIA's free NIM API (build.nvidia.com) — no paid tools or endpoints.

## 🛠️ Scripts

```bash
run.bat                        # venv setup + dev server (uvicorn --reload on :3000)
```

## 📁 Project layout

```
app.py                    # FastAPI app: pages + /api/* routes (incl. SSE chat)
config.py, db.py          # config, SQLite + sqlite-vec store
nvidia.py, embed.py       # NVIDIA NIM client (chat / embeddings)
chunk.py, ingest.py       # ingestion
vector.py                 # vector + keyword search
parsers/                  # pdf (pypdf) · docx (python-docx) · url (readability)
agents/                   # classify · retrieval · synthesize · orchestrator
templates/                # Jinja2 pages (projects, workspace, chat, rail, modals)
static/                   # app.js (streaming + UI) · globals.css
```

Built for the portfolio — fast, self-contained, and easy to demo. Drop in your free NVIDIA key and it's live.
