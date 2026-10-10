"""Shared priority admission and a network-attempt cap for one refresh cycle."""
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import heapq
import time

from bot.services.base_stats_provider import StatsServiceUnavailableError


@dataclass
class RefreshBudget:
    remaining: int = 3
    priority: int = 10

    def consume(self) -> None:
        if self.remaining <= 0:
            raise StatsServiceUnavailableError("Refresh request budget exhausted")
        self.remaining -= 1


refresh_budget: ContextVar[RefreshBudget | None] = ContextVar("refresh_budget", default=None)


class PriorityRequestGate:
    """One physical request, at least two seconds between starts, live ahead of batch."""
    def __init__(self) -> None:
        self._condition = asyncio.Condition()
        self._waiting: list[tuple[int, int]] = []
        self._serial = 0
        self._active = False
        self._last_start = 0.0

    @asynccontextmanager
    async def acquire(self, interval: float) -> AsyncIterator[None]:
        budget = refresh_budget.get()
        async with self._condition:
            self._serial += 1
            ticket = (-(budget.priority if budget else 10), self._serial)
            heapq.heappush(self._waiting, ticket)
            try:
                while self._active or self._waiting[0] != ticket:
                    await self._condition.wait()
                # Admit one waiter while spacing starts. Requests already in flight finish first.
                heapq.heappop(self._waiting)
                self._active = True
            except BaseException:
                self._waiting.remove(ticket)
                heapq.heapify(self._waiting)
                self._condition.notify_all()
                raise
        try:
            delay = interval - (time.monotonic() - self._last_start)
            if delay > 0:
                await asyncio.sleep(delay)
            if budget:
                budget.consume()
            self._last_start = time.monotonic()
            yield
        finally:
            async with self._condition:
                self._active = False
                self._condition.notify_all()
