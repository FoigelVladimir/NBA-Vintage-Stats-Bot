"""Await independent reads together while preserving caller-local freshness."""
import asyncio
from collections.abc import Awaitable
from typing import Any

from bot.services.screen_data_status import screen_reads


async def parallel_reads(*reads: Awaitable[Any], return_exceptions: bool = False) -> list[Any]:
    evidence: list[tuple[Any, ...]] = [()] * len(reads)

    async def read(index: int, operation: Awaitable[Any]) -> Any:
        token = screen_reads.set(())
        try:
            return await operation
        finally:
            evidence[index] = screen_reads.get()
            screen_reads.reset(token)

    tasks = [asyncio.create_task(read(index, operation)) for index, operation in enumerate(reads)]
    try:
        values = await asyncio.gather(*tasks, return_exceptions=True)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise
    finally:
        screen_reads.set(screen_reads.get() + tuple(item for group in evidence for item in group))
    for value in values:
        if isinstance(value, BaseException) and (not return_exceptions or not isinstance(value, Exception)):
            raise value
    return values
