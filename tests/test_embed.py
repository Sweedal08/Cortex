"""Tests for embed.embed_texts with mocked HTTP."""

import json

import httpx
import respx

from embed import embed_texts


def _embeddings_response(n):
    return {"data": [{"index": i, "embedding": [float(i + 1)] * 2048} for i in range(n)]}


@respx.mock
def test_embed_texts_calls_api_and_parses():
    def handler(request):
        return httpx.Response(200, json=_embeddings_response(2))

    respx.post("https://integrate.api.nvidia.com/v1/embeddings").mock(side_effect=handler)
    out = embed_texts(["a", "b"])
    assert len(out) == 2
    assert len(out[0]) == 2048
    assert out[0][0] == 1.0
    assert out[1][0] == 2.0


@respx.mock
def test_embed_texts_batches_in_chunks_of_64():
    def handler(request):
        n = len(json.loads(request.content)["input"])
        assert n <= 64
        return httpx.Response(200, json=_embeddings_response(n))

    respx.post("https://integrate.api.nvidia.com/v1/embeddings").mock(side_effect=handler)
    out = embed_texts([f"t{i}" for i in range(70)])
    assert len(out) == 70


@respx.mock
def test_embed_texts_caches_by_content():
    def handler(request):
        return httpx.Response(200, json=_embeddings_response(1))

    respx.post("https://integrate.api.nvidia.com/v1/embeddings").mock(side_effect=handler)
    first = embed_texts(["same text"])
    second = embed_texts(["same text"])
    assert first == second
    assert len(respx.calls) == 1


@respx.mock
def test_embed_texts_raises_on_missing_index():
    def handler(request):
        return httpx.Response(200, json={"data": [{"index": 1, "embedding": [0.0] * 2048}]})

    respx.post("https://integrate.api.nvidia.com/v1/embeddings").mock(side_effect=handler)
    try:
        embed_texts(["only-one"])
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass


@respx.mock
def test_embed_texts_raises_on_http_error():
    respx.post("https://integrate.api.nvidia.com/v1/embeddings").mock(
        return_value=httpx.Response(500, text="boom")
    )
    try:
        embed_texts(["x"])
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass
