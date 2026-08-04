"""Evidence retrieval — mirrors the old lib/agents/retrieval.ts."""

from db import get_db
from embed import embed_texts
from vector import search_chunks

SNIPPET_MAX = 1400


def retrieve_evidence(
    *,
    project_id: str,
    source_ids: list[str],
    question: str,
    per_source: int = 3,
) -> list[dict]:
    db = get_db()
    [query_vector] = embed_texts([question], "query")

    source_refs = source_ids
    if not source_refs:
        rows = db.execute(
            "SELECT id FROM sources WHERE project_id = ? AND status = 'ready'",
            (project_id,),
        ).fetchall()
        source_refs = [r["id"] for r in rows]
    if not source_refs:
        return []

    title_by_id: dict[str, str] = {}
    if source_refs:
        placeholders = ",".join("?" for _ in source_refs)
        rows = db.execute(
            f"SELECT id, title FROM sources WHERE project_id = ? AND id IN ({placeholders})",
            (project_id, *source_refs),
        ).fetchall()
        title_by_id = {r["id"]: r["title"] for r in rows}

    hits = search_chunks(
        project_id=project_id,
        source_ids=source_refs,
        query=query_vector,
        k=len(source_refs) * per_source * 2,
    )

    per_source_count: dict[str, int] = {}
    evidence: list[dict] = []
    for hit in hits:
        used = per_source_count.get(hit["sourceId"], 0)
        if used >= per_source:
            continue
        per_source_count[hit["sourceId"]] = used + 1
        evidence.append(
            {
                "id": f"src-{hit['chunkId']}",
                "kind": "source",
                "title": title_by_id.get(hit["sourceId"], "Document"),
                "source_id": hit["sourceId"],
                "content": hit["content"][:SNIPPET_MAX],
            }
        )
        if len(evidence) >= 12:
            break

    return evidence


def get_project_sources(project_id: str) -> list[dict]:
    db = get_db()
    rows = db.execute(
        "SELECT id, type, title, meta FROM sources WHERE project_id = ?",
        (project_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_ready_source_ids(project_id: str) -> list[str]:
    db = get_db()
    rows = db.execute(
        "SELECT id FROM sources WHERE project_id = ? AND status = 'ready'",
        (project_id,),
    ).fetchall()
    return [r["id"] for r in rows]
