"""Unit tests for config defaults."""

from config import Config, config, require_api_key


def test_defaults_are_sane():
    cfg = Config()
    assert cfg.chunk_size == 1100
    assert cfg.chunk_overlap == 200
    assert cfg.top_k == 8
    assert cfg.embedding_dim == 2048
    assert cfg.base_url.startswith("https://")
    assert cfg.chat_model and cfg.fast_model and cfg.embedding_model


def test_require_api_key_raises_when_missing(monkeypatch):
    monkeypatch.setattr(config, "api_key", "")
    try:
        require_api_key()
        assert False, "expected RuntimeError"
    except RuntimeError as e:
        assert "NVIDIA_API_KEY" in str(e)
