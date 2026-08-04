"""Question router — mirrors the old lib/agents/classify.ts."""

import json
import re

from config import config
from nvidia import chat_completion, get_message_text

SYSTEM = """You are the routing brain of a research assistant. Classify the user's question against their context.

Reply with ONLY a single JSON object and nothing else — no markdown, no code fences, no commentary:
{"mode": "grounded" | "compare"}

Rules:
- grounded: the question is answerable from the user's own sources.
- compare: question asks to compare/contrast/difference between 2+ sources or topics.
Return valid JSON only."""


def classify(question: str, sources: list[dict], selected_count: int) -> dict:
    titles = (
        "\n".join(f"- {s['title']} ({s['type']})" for s in sources)
        if sources
        else "(none — user has not uploaded anything)"
    )

    data = chat_completion(
        model=config.fast_model,
        temperature=0,
        max_tokens=300,
        messages=[
            {"role": "system", "content": SYSTEM},
            {
                "role": "user",
                "content": (
                    f"Available sources:\n{titles}\n\n"
                    f"Selected source count: {selected_count}\n\nQuestion: {question}"
                ),
            },
        ],
    )

    raw = get_message_text(data)
    mode = "grounded"
    try:
        parsed = json.loads(raw)
        if parsed.get("mode") in ("grounded", "compare"):
            mode = parsed["mode"]
    except json.JSONDecodeError:
        m = re.search(r'"mode"\s*:\s*"(grounded|compare)"', raw)
        if m:
            mode = m.group(1)
    return {"mode": mode}
