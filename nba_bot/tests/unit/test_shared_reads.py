import asyncio

import pytest

from bot.services.screen_data_status import note_read, screen_reads
from bot.services.shared_reads import SharedReads, share_read


class Reader:
    def __init__(self):
        self._shared_reads = SharedReads()
        self.calls = 0
        self.started = asyncio.Event()
        self.finish = asyncio.Event()
        self.cancelled = asyncio.Event()
        self.cancel_cleanup = asyncio.Event()
        self.cancel_cleanup.set()
        self.value = 1

    @share_read
    async def read(self, key=1, fail=False):
        self.calls += 1
        self.started.set()
        try:
            await self.finish.wait()
        except asyncio.CancelledError:
            self.cancelled.set()
            await self.cancel_cleanup.wait()
            raise
        note_read(stale=True, error_code=str(key))
        if fail:
            raise ValueError("unavailable")
        return {"values": [self.value]}


@pytest.mark.asyncio
async def test_overlapping_reads_share_work_and_copy_evidence_and_values():
    reader = Reader()

    async def screen(number):
        token = screen_reads.set(())
        try:
            note_read(error_code=f"own:{number}")
            value = await reader.read(key=1)
            return value, screen_reads.get()
        finally:
            screen_reads.reset(token)

    callers = [asyncio.create_task(screen(number)) for number in range(100)]
    await reader.started.wait()
    await asyncio.sleep(0)
    callers[0].cancel()
    reader.finish.set()
    results = await asyncio.gather(*callers, return_exceptions=True)
    assert isinstance(results[0], asyncio.CancelledError)
    assert reader.calls == 1
    for number, (value, evidence) in enumerate(results[1:], 1):
        assert value == {"values": [1]}
        assert [row[-1] for row in evidence] == [f"own:{number}", "1"]
    results[1][0]["values"].append(2)
    assert results[2][0] == {"values": [1]}
    assert not reader._shared_reads.pending
    reader.value = 3
    assert await reader.read() == {"values": [3]}
    assert reader.calls == 2  # No completed-result cache, even on an immediate repeat.


@pytest.mark.asyncio
async def test_last_cancelled_waiter_cancels_read_and_releases_registry():
    reader = Reader()
    reader.cancel_cleanup.clear()
    caller = asyncio.create_task(reader.read())
    await reader.started.wait()
    caller.cancel()
    with pytest.raises(asyncio.CancelledError):
        await caller
    await reader.cancelled.wait()
    assert not reader._shared_reads.pending
    # A new screen must not join the old read while its cancellation cleanup waits.
    replacement = asyncio.create_task(reader.read())
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert reader.calls == 2
    reader.cancel_cleanup.set()
    reader.finish.set()
    assert await replacement == {"values": [1]}
    await asyncio.sleep(0)
    assert not reader._shared_reads.pending


@pytest.mark.asyncio
async def test_errors_preserve_each_screen_evidence_and_do_not_cache():
    reader = Reader()

    async def screen():
        token = screen_reads.set(())
        try:
            with pytest.raises(ValueError, match="unavailable"):
                await reader.read(fail=True)
            return screen_reads.get()
        finally:
            screen_reads.reset(token)

    callers = [asyncio.create_task(screen()) for _ in range(5)]
    await reader.started.wait()
    await asyncio.sleep(0)
    reader.finish.set()
    results = await asyncio.gather(*callers)
    assert reader.calls == 1
    assert all(len(evidence) == 1 and evidence[0][-1] == "1" for evidence in results)
    assert not reader._shared_reads.pending
    assert await reader.read(key=2) == {"values": [1]}
    assert reader.calls == 2


@pytest.mark.asyncio
async def test_different_keys_do_not_serialize():
    reader = Reader()
    callers = [asyncio.create_task(reader.read(key=number)) for number in (1, 2)]
    await reader.started.wait()
    await asyncio.sleep(0)
    assert reader.calls == 2
    reader.finish.set()
    await asyncio.gather(*callers)
