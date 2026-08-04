"""Vector search + keyword search — mirrors the old lib/vector.ts."""

from config import config
from db import bind_vec, get_db


def search_chunks(
    project_id: str,
    query,
    source_ids: list[str] | None = None,
    k: int | None = None,
) -> list[dict]:
    db = get_db()
    k = k or config.top_k
    query_blob = bind_vec(query)

    base = (
        "SELECT v.rowid AS vec_rowid, v.distance, c.id AS chunkId, "
        "c.source_id AS sourceId, c.project_id AS projectId, "
        "c.chunk_index AS chunkIndex, c.content "
        "FROM vec_chunks v "
        "JOIN chunks c ON c.vector_rowid = v.rowid "
    )
    if source_ids:
        placeholders = ",".join("?" for _ in source_ids)
        sql = (
            base
            + f"WHERE v.embedding MATCH ? AND k = ? AND c.project_id = ? "
            f"AND c.source_id IN ({placeholders}) ORDER BY v.distance"
        )
        rows = db.execute(sql, (query_blob, k, project_id, *source_ids)).fetchall()
    else:
        sql = (
            base
            + "WHERE v.embedding MATCH ? AND k = ? AND c.project_id = ? "
            "ORDER BY v.distance"
        )
        rows = db.execute(sql, (query_blob, k, project_id)).fetchall()
    return [dict(r) for r in rows]


def keyword_search(project_id: str, query: str, limit: int = 12) -> list[dict]:
    db = get_db()
    like = f"%{query}%"
    rows = db.execute(
        "SELECT id AS chunkId, source_id AS sourceId, chunk_index AS chunkIndex, content "
        "FROM chunks "
        "WHERE project_id = ? AND content LIKE ? "
        "ORDER BY length(content) LIMIT ?",
        (project_id, like, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def delete_chunks_for_source(source_id: str) -> None:
    db = get_db()
    rows = db.execute(
        "SELECT vector_rowid FROM chunks WHERE source_id = ? AND vector_rowid IS NOT NULL",
        (source_id,),
    ).fetchall()
    for r in rows:
        db.execute("DELETE FROM vec_chunks WHERE rowid = ?", (r["vector_rowid"],))
    db.execute("DELETE FROM chunks WHERE source_id = ?", (source_id,))
    db.commit()
