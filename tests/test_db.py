"""Tests for db schema and bind_vec."""

import struct

from db import bind_vec


def test_migration_creates_all_tables(tmp_db):
    tables = {
        r[0]
        for r in tmp_db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"projects", "sources", "chunks", "vec_chunks", "messages"} <= tables


def test_bind_vec_returns_float32_bytes(tmp_db):
    b = bind_vec([1.0, 2.0, 3.0])
    assert isinstance(b, bytes)
    assert len(b) == 12
    assert struct.unpack("<3f", b[:12]) == (1.0, 2.0, 3.0)


def test_bind_vec_empty(tmp_db):
    assert isinstance(bind_vec([]), bytes)


def test_foreign_keys_enabled(tmp_db):
    assert tmp_db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
