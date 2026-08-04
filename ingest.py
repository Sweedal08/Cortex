"""Ingestion pipeline — mirrors the old lib/ingest.ts."""

from chunk import chunk_text
from config import config
from db import bind_vec, get_db
from embed import embed_texts


def process_source_text(source_id: str, project_id: str, text: str) -> dict:
    db = get_db()
    chunks = chunk_text(text, config.chunk_size, config.chunk_overlap)
    if not chunks:
        raise RuntimeError("No readable text found in this source.")

    vectors = embed_texts(chunks)

    cur = db.cursor()
    for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
        cur.execute(
            "INSERT INTO chunks (source_id, project_id, chunk_index, content) "
            "VALUES (?, ?, ?, ?)",
            (source_id, project_id, i, chunk),
        )
        chunk_id = cur.lastrowid
        cur.execute("INSERT INTO vec_chunks (embedding) VALUES (?)", (bind_vec(vec),))
        vec_rowid = cur.lastrowid
        cur.execute(
            "UPDATE chunks SET vector_rowid = ? WHERE id = ?", (vec_rowid, chunk_id)
        )
    cur.execute("UPDATE sources SET status = 'ready', error = NULL WHERE id = ?", (source_id,))
    db.commit()

    return {"chunks": len(chunks)}


def set_source_error(source_id: str, error: str) -> None:
    db = get_db()
    db.execute(
        "UPDATE sources SET status = 'error', error = ? WHERE id = ?",
        (error[:300], source_id),
    )
    db.commit()
