"""Tests for the agent orchestrator event flow."""

import asyncio

import pytest
from unittest.mock import patch

from agents.orchestrator import run_agent

EVIDENCE = [
    {
        "id": "e1",
        "kind": "source",
        "title": "Doc",
        "source_id": "s",
        "content": "Evidence text here.",
    }
]


def _seed(db):
    db.execute(
        "INSERT INTO projects (id, name, created_at, updated_at) VALUES ('p', 'Proj', 1, 1)"
    )
    db.execute(
        "INSERT INTO sources (id, project_id, type, title, status, created_at) "
        "VALUES ('s', 'p', 'text', 'Doc', 'ready', 1)"
    )
    db.commit()


async def _drain(agen):
    return [e async for e in agen]


def _collect(*args, **kwargs):
    return asyncio.run(_drain(run_agent(*args, **kwargs)))


def test_run_agent_requires_selection(tmp_db):
    _seed(tmp_db)
    with pytest.raises(RuntimeError, match="Select at least one source"):
        _collect(project_id="p", question="Q", selected_source_ids=[], history=[])


def test_run_agent_ignores_unselected_sources(tmp_db):
    _seed(tmp_db)
    with pytest.raises(RuntimeError, match="Select at least one source"):
        _collect(project_id="p", question="Q", selected_source_ids=["unknown-id"], history=[])


def test_run_agent_full_flow(tmp_db):
    _seed(tmp_db)
    with (
        patch("agents.orchestrator.classify", return_value={"mode": "grounded"}),
        patch("agents.orchestrator.retrieve_evidence", return_value=EVIDENCE),
        patch("agents.orchestrator.synthesize", return_value=iter(["Hello ", "world"])),
    ):
        events = _collect(
            project_id="p", question="Q", selected_source_ids=["s"], history=[]
        )
    types = [e["type"] for e in events]
    assert types[0] == "status"
    assert "citations" in types
    assert "token" in types
    assert types[-1] == "done"
    done = events[-1]
    assert done["content"] == "Hello world"
    assert done["citations"][0]["source_id"] == "s"
    assert done["mode"] == "grounded"


def test_run_agent_compare_uses_per_source_4(tmp_db):
    _seed(tmp_db)
    calls = {}

    def fake_retrieve(**kwargs):
        calls.update(kwargs)
        return EVIDENCE

    with (
        patch("agents.orchestrator.classify", return_value={"mode": "compare"}),
        patch("agents.orchestrator.retrieve_evidence", side_effect=fake_retrieve),
        patch("agents.orchestrator.synthesize", return_value=iter(["x"])),
    ):
        events = _collect(
            project_id="p", question="Compare", selected_source_ids=["s"], history=[]
        )
    assert events[-1]["type"] == "done"
    assert calls.get("per_source") == 4
