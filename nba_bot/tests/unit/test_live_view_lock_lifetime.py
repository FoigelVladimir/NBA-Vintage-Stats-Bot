import asyncio

import pytest

from bot.services.live_screen_updates import LiveScreenUpdates


@pytest.mark.asyncio
async def test_navigation_history_does_not_accumulate_message_locks():
    service = LiveScreenUpdates(capacity=1)
    for number in range(5000):
        async with service.message_lock(1, number):
            assert len(service._locks) == 1
    assert not service._locks


@pytest.mark.asyncio
async def test_distinct_messages_never_share_overflow_while_same_message_waits():
    service = LiveScreenUpdates(capacity=1)
    # Keep enough references to exceed the old 2*capacity limit.
    first, second = service.message_lock(1, 1), service.message_lock(1, 2)
    third, fourth = service.message_lock(1, 3), service.message_lock(2, 3)
    assert len({id(lock) for lock in (first, second, third, fourth)}) == 4
    blocked, independent = asyncio.Event(), asyncio.Event()

    async def enter(chat_id, signal):
        async with service.message_lock(chat_id, 3):
            signal.set()

    tasks = []
    try:
        async with third:
            tasks = [asyncio.create_task(enter(1, blocked)),
                     asyncio.create_task(enter(2, independent))]
            await asyncio.wait_for(independent.wait(), timeout=1)
            assert not blocked.is_set()
            tasks[0].cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        # Cancelling the queued navigation must not leave an orphan owner.
        async with service.message_lock(1, 3):
            assert third.locked()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
