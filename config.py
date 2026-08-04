"""Cortex configuration — mirrors the old lib/config.ts."""

import os

from dotenv import load_dotenv

load_dotenv()

_DEFAULTS = {
    "NVIDIA_API_KEY": "",
    "NVIDIA_BASE_URL": "https://integrate.api.nvidia.com/v1",
    "CHAT_MODEL": "nvidia/nemotron-3-super-120b-a12b",
    "FAST_MODEL": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
    "EMBEDDING_MODEL": "nvidia/llama-nemotron-embed-1b-v2",
    "EMBEDDING_DIM": "2048",
}


def _get(key: str) -> str:
    return os.environ.get(key) or _DEFAULTS[key]


class Config:
    api_key: str
    base_url: str
    chat_model: str
    fast_model: str
    embedding_model: str
    embedding_dim: int
    chunk_size: int = 1100
    chunk_overlap: int = 200
    top_k: int = 8

    def __init__(self) -> None:
        self.api_key = _get("NVIDIA_API_KEY")
        self.base_url = _get("NVIDIA_BASE_URL")
        self.chat_model = _get("CHAT_MODEL")
        self.fast_model = _get("FAST_MODEL")
        self.embedding_model = _get("EMBEDDING_MODEL")
        self.embedding_dim = int(_get("EMBEDDING_DIM") or "2048")


config = Config()


def require_api_key() -> str:
    if not config.api_key:
        raise RuntimeError(
            "NVIDIA_API_KEY is not set. Get a free key at https://build.nvidia.com "
            "and add it to .env."
        )
    return config.api_key
