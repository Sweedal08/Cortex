"""Tests for classify, context building, citations, and synthesize history handling."""

from unittest.mock import patch

from agents.classify import classify
from agents.synthesize import build_context, evidence_to_citations, synthesize

SRC = {"id": "a", "kind": "source", "title": "Doc A", "source_id": "s1", "content": "x" * 250}


def _chat(content):
    return {"choices": [{"message": {"content": content}}]}


# --- classify ------------------------------------------------------------- #
def test_classify_grounded():
    with patch("agents.classify.chat_completion", return_value=_chat('{"mode": "grounded"}')):
        assert classify("What is X?", [], 0)["mode"] == "grounded"


def test_classify_compare():
    with patch("agents.classify.chat_completion", return_value=_chat('{"mode": "compare"}')):
        assert classify("Compare A and B", [{"title": "A", "type": "pdf"}], 2)["mode"] == "compare"


def test_classify_falls_back_to_grounded_on_bad_json():
    with patch("agents.classify.chat_completion", return_value=_chat("not json at all")):
        assert classify("Anything", [], 0)["mode"] == "grounded"


def test_classify_extracts_mode_via_regex():
    with patch(
        "agents.classify.chat_completion",
        return_value=_chat('Some text then {"mode": "compare"} more text'),
    ):
        assert classify("Compare", [], 2)["mode"] == "compare"


# --- build_context -------------------------------------------------------- #
def test_build_context_numbers_sources_globally():
    evidence = [
        {"id": "a", "kind": "source", "title": "Doc A", "source_id": "s1", "content": "AAA"},
        {"id": "b", "kind": "source", "title": "Doc B", "source_id": "s2", "content": "BBB"},
        {"id": "c", "kind": "source", "title": "Doc A", "source_id": "s1", "content": "AAA2"},
    ]
    ctx = build_context(evidence)
    assert "[1] Document: Doc A" in ctx
    assert "[2] Document: Doc B" in ctx
    assert ctx.count("[1] Document") == 1
    assert "AAA" in ctx and "AAA2" in ctx
    assert "BBB" in ctx


# --- evidence_to_citations ------------------------------------------------ #
def test_evidence_to_citations_dedupes_by_source():
    cites = evidence_to_citations([SRC, {**SRC, "content": "y"}, {**SRC, "source_id": "s2", "title": "Doc B"}])
    assert [c["label"] for c in cites] == [1, 2]
    assert cites[0]["title"] == "Doc A"
    assert cites[1]["title"] == "Doc B"
    assert cites[0]["source_id"] == "s1"


# --- synthesize history filtering (regression for leaked old answers) ----- #
def test_synthesize_only_passes_prior_user_questions():
    history = [
        {"role": "user", "content": "q1"},
        {"role": "assistant", "content": "secret leaked answer about other sources"},
        {"role": "user", "content": "q2"},
    ]
    sent = {}

    def fake_stream(**kwargs):
        sent.update(kwargs)
        yield "token"

    with patch("agents.synthesize.stream_chat", side_effect=fake_stream):
        out = list(
            synthesize(
                question="q3",
                evidence=[SRC],
                history=history,
                mode="grounded",
            )
        )
    assert out == ["token"]
    msgs = sent["messages"]
    assert msgs[-1] == {"role": "user", "content": "q3"}
    assert all(m["role"] != "assistant" for m in msgs)
    joined = " ".join(str(m) for m in msgs)
    assert "secret leaked answer" not in joined
    assert "q1" in joined and "q2" in joined


def test_compare_mode_injects_comparison_instructions():
    sent = {}

    def fake_stream(**kwargs):
        sent.update(kwargs)
        yield "x"

    with patch("agents.synthesize.stream_chat", side_effect=fake_stream):
        list(
            synthesize(
                question="Compare",
                evidence=[SRC],
                history=[],
                mode="compare",
            )
        )
    system = sent["messages"][0]["content"]
    assert "COMPARISON" in system
    assert "Bottom line" in system


def test_synthesize_empty_history_is_fine():
    sent = {}

    def fake_stream(**kwargs):
        sent.update(kwargs)
        yield "x"

    with patch("agents.synthesize.stream_chat", side_effect=fake_stream):
        list(synthesize(question="Q", evidence=[SRC], history=[], mode="grounded"))
    assert len(sent["messages"]) == 2  # system + user only
