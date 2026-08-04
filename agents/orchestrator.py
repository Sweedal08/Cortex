"""Agent orchestrator — mirrors the old lib/agents/orchestrator.ts."""

import asyncio
import json

from agents.classify import classify
from agents.retrieval import (
    get_project_sources,
    get_ready_source_ids,
    retrieve_evidence,
)
from agents.synthesize import evidence_to_citations, synthesize
from db import get_db
from ids import new_id, now


async def run_agent(
    *,
    project_id: str,
    question: str,
    selected_source_ids: list[str],
    history: list[dict],
):
    db = get_db()
    project = db.execute("SELECT id, name FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not project:
        raise RuntimeError("Project not found.")

    sources = get_project_sources(project_id)
    ready_ids = get_ready_source_ids(project_id)
    selected = [i for i in selected_source_ids if i in ready_ids]

    yield {"type": "status", "message": "Analyzing your question…"}

    if not selected:
        raise RuntimeError("Select at least one source to ask about.")

    mode = classify(question, sources, len(selected))["mode"]

    if mode == "compare":
        yield {
            "type": "status",
            "message": "Scanning each source to build a side-by-side comparison…",
        }
        evidence = retrieve_evidence(
            project_id=project_id,
            source_ids=selected,
            question=question,
            per_source=4,
        )
    else:
        yield {
            "type": "status",
            "message": "Searching your sources for the most relevant passages…",
        }
        evidence = retrieve_evidence(
            project_id=project_id,
            source_ids=selected,
            question=question,
            per_source=3,
        )

    if not evidence:
        raise RuntimeError(
            "I could not find any relevant information. Try asking differently or uploading more sources."
        )

    citations = evidence_to_citations(evidence)
    yield {"type": "citations", "citations": citations}

    status_text = {
        "grounded": "Writing a grounded answer…",
        "compare": "Writing the comparison…",
    }
    yield {"type": "status", "message": status_text[mode]}

    content = ""
    for token in synthesize(
        question=question, evidence=evidence, history=history, mode=mode
    ):
        content += token
        yield {"type": "token", "text": token}
        await asyncio.sleep(0)

    if not content.strip():
        raise RuntimeError("The model returned an empty response. Please try again.")

    yield {"type": "done", "content": content, "citations": citations, "mode": mode}


def save_message(
    project_id: str,
    role: str,
    content: str,
    citations: list[dict] | None = None,
) -> None:
    db = get_db()
    db.execute(
        "INSERT INTO messages (id, project_id, role, content, citations, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            new_id(),
            project_id,
            role,
            content,
            json.dumps(citations) if citations else None,
            now(),
        ),
    )
    db.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now(), project_id))
    db.commit()
