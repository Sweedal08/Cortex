"""Embeddings client with an in-memory cache — mirrors the old lib/embed.ts."""

import hashlib

import httpx

from config import config, require_api_key

TIMEOUT = httpx.Timeout(120.0, connect=20.0)

_cache: dict[str, list[float]] = {}


def _hash(text: str) -> str:
    return hashlib.blake2b(text.encode("utf-8"), digest_size=8).hexdigest()


def _embed_batch(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    body = {
        "model": config.embedding_model,
        "input": texts,
        "input_type": input_type,
    }
    with httpx.Client(timeout=TIMEOUT) as client:
        res = client.post(
            f"{config.base_url}/embeddings",
            headers={
                "Authorization": f"Bearer {require_api_key()}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        if res.status_code != 200:
            raise RuntimeError(f"Embeddings error {res.status_code}: {res.text}")
        data = res.json()

    out: list[list[float] | None] = [None] * len(texts)
    for item in data.get("data", []):
        idx = item.get("index")
        if isinstance(idx, int) and 0 <= idx < len(out):
            out[idx] = item.get("embedding")
    if any(v is None for v in out):
        raise RuntimeError("Embedding response missing an index.")
    return [v for v in out if v is not None]  # type: ignore[return-value]


def embed_texts(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    results: list[list[float]] = []
    batch_size = 64
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        keys = [_hash(t) for t in batch]
        cached = [_cache.get(k) for k in keys]
        missing = [j for j, c in enumerate(cached) if c is None]
        if missing:
            fresh = _embed_batch([batch[j] for j in missing], input_type)
            for j, v in zip(missing, fresh):
                _cache[keys[j]] = v
        results.extend(_cache[k] for k in keys)
    return results
