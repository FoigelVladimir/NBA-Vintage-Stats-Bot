"""Runtime tuning must never disable collection or leak into another runtime."""
import gc

import pytest

from bot.runtime_gc import runtime_gc_policy


def test_threshold_and_collector_state_restore_even_after_failure():
    original = gc.get_threshold()
    enabled = gc.isenabled()
    with pytest.raises(RuntimeError, match="startup failed"):
        with runtime_gc_policy(20000):
            assert gc.get_threshold() == (20000, original[1], original[2])
            assert gc.isenabled() == enabled
            raise RuntimeError("startup failed")
    assert gc.get_threshold() == original
    assert gc.isenabled() == enabled


def test_nested_runtime_restores_the_outer_policy_without_enabling_disabled_gc():
    original = gc.get_threshold()
    enabled = gc.isenabled()
    gc.disable()
    try:
        with runtime_gc_policy(20000):
            with runtime_gc_policy(700):
                assert gc.get_threshold()[0] == 700
                assert not gc.isenabled()
            assert gc.get_threshold()[0] == 20000
        assert gc.get_threshold() == original
        assert not gc.isenabled()
    finally:
        if enabled:
            gc.enable()


@pytest.mark.parametrize("invalid", [0, -1, True, 699, 1_000_001, "20000"])
def test_invalid_threshold_cannot_disable_or_change_gc(invalid):
    original = gc.get_threshold()
    with pytest.raises(ValueError):
        with runtime_gc_policy(invalid):
            pytest.fail("invalid policy entered")
    assert gc.get_threshold() == original
