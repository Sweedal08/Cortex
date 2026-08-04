"""NVIDIA NIM OpenAI-compatible client — mirrors the old lib/nvidia.ts."""

import json

import httpx

from config import config, require_api_key

TIMEOUT = httpx.Timeout(120.0, connect=20.0)


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {require_api_key()}",
        "Content-Type": "application/json",
    }


def chat_completion(
    *,
    model: str | None = None,
    messages: list[dict],
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict | None = None,
    stream: bool = False,
) -> dict:
    body: dict = {
        "model": model or config.chat_model,
        "messages": messages,
        "stream": stream,
    }
    if response_format is not None:
        body["response_format"] = response_format
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens:
        body["max_tokens"] = max_tokens
    with httpx.Client(timeout=TIMEOUT) as client:
        res = client.post(
            f"{config.base_url}/chat/completions", headers=_headers(), json=body
        )
        if res.status_code != 200:
            raise RuntimeError(f"NVIDIA error {res.status_code}: {res.text}")
        return res.json()


def get_message_text(data: dict) -> str:
    try:
        content = data["choices"][0]["message"]["content"]
        return content if isinstance(content, str) else ""
    except (KeyError, IndexError, TypeError):
        return ""


def stream_chat(
    *,
    model: str | None = None,
    messages: list[dict],
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict | None = None,
):
    """Yield text deltas from an SSE chat stream."""
    body: dict = {
        "model": model or config.chat_model,
        "messages": messages,
        "stream": True,
    }
    if response_format is not None:
        body["response_format"] = response_format
    if temperature is not None:
        body["temperature"] = temperature
    if max_tokens:
        body["max_tokens"] = max_tokens
    with httpx.Client(timeout=TIMEOUT) as client:
        with client.stream(
            "POST", f"{config.base_url}/chat/completions", headers=_headers(), json=body
        ) as res:
            if res.status_code != 200:
                raise RuntimeError(f"NVIDIA error {res.status_code}: {res.text}")
            for line in res.iter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    chunk = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                try:
                    delta = chunk["choices"][0]["delta"]["content"]
                except (KeyError, IndexError, TypeError):
                    continue
                if isinstance(delta, str) and delta:
                    yield delta
