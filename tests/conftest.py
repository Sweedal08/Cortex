"""Shared fixtures: temp SQLite DB + module import path."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import db as db_module


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    """A fresh SQLite DB (with sqlite-vec) on a temp path."""
    monkeypatch.setattr(db_module, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db_module, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(db_module, "UPLOADS_DIR", tmp_path / "uploads")
    monkeypatch.setattr(db_module, "_db", None)
    conn = db_module.get_db()
    yield conn
    db_module._db = None
    conn.close()
