"""Tests for the NVIDIA client (chat_completion, stream_chat, get_message_text)."""

import json

import httpx
import respx

from nvidia import chat_completion, get_message_text, stream_chat


@respx.mock
def test_chat_completion_builds_body_and_parses():
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "Hi there"}}]})

    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(side_effect=handler)
    data = chat_completion(model="custom-model", messages=[{"role": "user", "content": "hi"}])
    assert get_message_text(data) == "Hi there"
    assert captured["model"] == "custom-model"
    assert captured["stream"] is False


@respx.mock
def test_chat_completion_includes_optional_params():
    captured = {}

    def handler(request):
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]})

    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(side_effect=handler)
    chat_completion(
        messages=[{"role": "user", "content": "hi"}],
        temperature=0.2,
        max_tokens=100,
        response_format={"type": "json_object"},
    )
    assert captured["temperature"] == 0.2
    assert captured["max_tokens"] == 100
    assert captured["response_format"] == {"type": "json_object"}


@respx.mock
def test_chat_completion_raises_on_error():
    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(401, text="unauthorized")
    )
    try:
        chat_completion(messages=[{"role": "user", "content": "hi"}])
        assert False, "expected RuntimeError"
    except RuntimeError as e:
        assert "401" in str(e)


@respx.mock
def test_stream_chat_yields_deltas_only():
    payloads = [
        '{"choices":[{"delta":{"content":"Hel"}}]}',
        '{"choices":[{"delta":{"content":"lo"}}]}',
        '{"choices":[{"delta":{}}]}',
        '{"choices":[{"delta":{"content":" world"}}]}',
        "[DONE]",
    ]
    respx.post("https://integrate.api.nvidia.com/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            text="".join(f"data: {p}\n\n" for p in payloads),
            headers={"content-type": "text/event-stream"},
        )
    )
    assert list(stream_chat(messages=[{"role": "user", "content": "hi"}])) == [
        "Hel",
        "lo",
        " world",
    ]


def test_get_message_text_edge_cases():
    assert get_message_text({}) == ""
    assert get_message_text({"choices": []}) == ""
    assert get_message_text({"choices": [{"message": {}}]}) == ""
    assert get_message_text({"choices": [{"message": {"content": "ok"}}]}) == "ok"
