import asyncio

import pytest

from bot.services.parallel_reads import parallel_reads
from bot.services.screen_data_status import note_read, screen_reads


@pytest.mark.asyncio
async def test_reads_overlap_and_merge_evidence_in_input_order():
    started = [asyncio.Event(), asyncio.Event()]

    async def read(index):
        assert screen_reads.get() == ()
        started[index].set()
        await started[1 - index].wait()
        note_read(error_code=str(index))
        return {"value": index}

    token = screen_reads.set(())
    try:
        note_read(error_code="parent")
        assert await asyncio.wait_for(parallel_reads(read(0), read(1)), 2) == [{"value": 0}, {"value": 1}]
        assert [row[-1] for row in screen_reads.get()] == ["parent", "0", "1"]
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
@pytest.mark.parametrize("return_exceptions", [False, True])
async def test_errors_preserve_evidence_and_drain_other_reads(return_exceptions):
    finished = asyncio.Event()
    error = ValueError("unavailable")

    async def fail():
        note_read(unavailable=True, error_code="failed")
        raise error

    async def success():
        await asyncio.sleep(0)
        note_read(error_code="success")
        finished.set()
        return 7

    token = screen_reads.set(())
    try:
        if return_exceptions:
            assert await parallel_reads(fail(), success(), return_exceptions=True) == [error, 7]
        else:
            with pytest.raises(ValueError) as raised:
                await parallel_reads(fail(), success())
            assert raised.value is error
        assert finished.is_set()
        assert [row[-1] for row in screen_reads.get()] == ["failed", "success"]
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
async def test_parent_cancellation_waits_for_every_child_cleanup():
    started = [asyncio.Event(), asyncio.Event()]
    cleaned = []
    cleanup_allowed = asyncio.Event()

    async def read(index):
        started[index].set()
        try:
            await asyncio.Future()
        finally:
            await cleanup_allowed.wait()
            cleaned.append(index)

    task = asyncio.create_task(parallel_reads(read(0), read(1)))
    await asyncio.gather(*(event.wait() for event in started))
    task.cancel()
    await asyncio.sleep(0)
    assert not task.done()
    cleanup_allowed.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert sorted(cleaned) == [0, 1]
