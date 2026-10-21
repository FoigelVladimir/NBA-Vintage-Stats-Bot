"""Share pending work with caller-owned values and optional task-local evidence."""
import asyncio
from collections.abc import Awaitable, Callable, Hashable
from contextvars import ContextVar
from copy import deepcopy
from typing import Any


class PendingReads:
    def __init__(self, *, copy_value: Callable[[Any], Any] = deepcopy,
                 evidence: ContextVar[tuple[Any, ...]] | None = None) -> None:
        self.pending: dict[Hashable, list[Any]] = {}
        self._copy_value = copy_value
        self._evidence = evidence

    async def run(self, key: Hashable, operation: Callable[[], Awaitable[Any]]) -> Any:
        entry = self.pending.get(key)
        if entry is None and len(self.pending) >= 512:
            # Saturation changes coalescing, not ownership of returned values.
            return self._copy_value(await operation())
        evidence = self._evidence
        if entry is None or entry[0].done():
            async def read() -> tuple[Any, tuple[Any, ...], Exception | None]:
                token = evidence.set(()) if evidence is not None else None
                try:
                    try:
                        value = await operation()
                    except Exception as exc:
                        return None, evidence.get() if evidence is not None else (), exc
                    return value, evidence.get() if evidence is not None else (), None
                finally:
                    if evidence is not None and token is not None:
                        evidence.reset(token)

            task = asyncio.create_task(read())
            entry = [task, 0]
            self.pending[key] = entry

            def release(done: asyncio.Task[Any]) -> None:
                if self.pending.get(key) is entry:
                    del self.pending[key]
                if not done.cancelled():
                    done.exception()

            task.add_done_callback(release)
        entry[1] += 1
        try:
            value, inherited, error = await asyncio.shield(entry[0])
            if evidence is not None:
                evidence.set(evidence.get() + inherited)
            if error is not None:
                raise error
            return self._copy_value(value)
        finally:
            entry[1] -= 1
            if entry[1] == 0 and not entry[0].done():
                if self.pending.get(key) is entry:
                    del self.pending[key]
                entry[0].cancel()
