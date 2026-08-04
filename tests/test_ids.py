"""Unit tests for ids.new_id / ids.now."""

import time

from ids import new_id, now


def test_new_id_is_unique_uuid():
    a, b = new_id(), new_id()
    assert a != b
    assert len(a) == 36
    assert a.count("-") == 4


def test_now_is_epoch_milliseconds():
    t = now()
    assert abs(t - time.time() * 1000) < 5000
