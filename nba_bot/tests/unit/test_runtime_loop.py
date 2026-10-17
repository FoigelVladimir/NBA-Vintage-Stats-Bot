import asyncio
import sys
from types import SimpleNamespace

import pytest

from bot.runtime_loop import run


async def answer():
    return 42


def test_default_loop_runs_and_closes():
    assert run(answer()) == 42


def test_uvloop_is_explicit_and_uses_same_entry_coroutine(monkeypatch):
    calls = []
    def alternative(coroutine):
        calls.append(True)
        return asyncio.run(coroutine)
    monkeypatch.setitem(sys.modules, 'uvloop', SimpleNamespace(run=alternative))
    assert run(answer(), backend='uvloop') == 42
    assert calls == [True]


@pytest.mark.parametrize('backend', ['missing', 'uvloop'])
def test_unavailable_backend_does_not_silently_change_measurement(monkeypatch, backend):
    monkeypatch.setitem(sys.modules, 'uvloop', None)
    coroutine = answer()
    with pytest.raises((ValueError, RuntimeError)):
        run(coroutine, backend=backend)
    assert coroutine.cr_frame is None
