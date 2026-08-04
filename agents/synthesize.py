"""Answer synthesis — mirrors the old lib/agents/synthesize.ts."""

from config import config
from nvidia import stream_chat

SYSTEM_CORE = """You are Cortex, a meticulous, fast AI research assistant built on Google NotebookLM principles.

HARD RULES:
- Answer ONLY the specific question asked. Do NOT summarize or list everything from the sources unless the user explicitly asks for a summary.
- Answer ONLY from the numbered SOURCES below. Never invent facts, numbers, or claims.
- The chat history below may contain older answers or references to other documents — IGNORE all of it for facts. Only the numbered SOURCES in this message are valid to cite.
- NEVER reproduce sources verbatim. Condense, group, and restructure the relevant facts in your own words — quote only tiny key phrases.
- If the sources don't answer the question, say "The provided sources don't cover this" and be honest about what's missing.
- Cite inline with superscript-style references like [1], [2] right after each claim you make. Use the exact source numbers below — one number per document.
- Format beautifully for reading: use ## markdown headings, **bold** key terms, bullet lists, and numbered lists. Use a table whenever you compare or contrast multiple items.
- Be concise and dense: no filler, no fluff. Prefer short paragraphs and scannable structure.
- Reply in the same language the user writes in.
- Always complete your answer: cover the full scope of the question before stopping."""

MODE_EXTRAS = {
    "grounded": (
        "Mode: answer strictly from the user-uploaded sources. Focus on the specific "
        "question — do not produce a general summary. Ground every claim in one of the sources."
    ),
    "compare": (
        "Mode: COMPARISON. Organize the answer as a clear comparison — start with an overview, "
        "add a comparison table, then per-source details, then a short \"Bottom line\" verdict. "
        "Note where sources agree and disagree explicitly."
    ),
}


def build_context(evidence: list[dict]) -> str:
    by_source: dict[str, dict] = {}
    for e in evidence:
        key = e.get("source_id") or e["id"]
        entry = by_source.setdefault(key, {"title": e["title"], "chunks": []})
        entry["chunks"].append(e["content"])
    parts: list[str] = []
    n = 1
    for entry in by_source.values():
        parts.append(f"[{n}] Document: {entry['title']}\n" + "\n\n".join(entry["chunks"]))
        n += 1
    return "\n=== SOURCES ===\n" + "\n\n".join(parts) + "\n=== END SOURCES ==="


def synthesize(*, question: str, evidence: list[dict], history: list[dict], mode: str):
    system = f"{SYSTEM_CORE}\n\n{MODE_EXTRAS[mode]}\n{build_context(evidence)}"
    prior = [
        m["content"] for m in history if m.get("role") == "user" and m.get("content")
    ]
    messages: list[dict] = [{"role": "system", "content": system}]
    if prior:
        messages.append(
            {
                "role": "system",
                "content": "Earlier in this conversation the user asked:\n"
                + "\n".join(f"- {c}" for c in prior[-5:]),
            }
        )
    messages.append({"role": "user", "content": question})
    yield from stream_chat(
        model=config.chat_model,
        messages=messages,
        temperature=0.3,
        max_tokens=4096,
    )


def evidence_to_citations(evidence: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    n = 1
    for e in evidence:
        key = e.get("source_id") or e["id"]
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "label": n,
                "title": e["title"],
                "kind": e["kind"],
                "source_id": e.get("source_id"),
                "snippet": e["content"][:200],
            }
        )
        n += 1
    return out
