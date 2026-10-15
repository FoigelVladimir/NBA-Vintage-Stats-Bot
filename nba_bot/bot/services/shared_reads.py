"""Share overlapping reads without retaining a completed or stale result."""

from collections.abc import Awaitable, Callable
from functools import wraps
from inspect import signature
import json
from typing import Any

from bot.domain.pending_reads import PendingReads
from bot.services.screen_data_status import screen_reads
from bot.services.screen_copy import copy_screen_value


class SharedReads(PendingReads):
    def __init__(self) -> None:
        # Keep the service's evidence and its replaceable copying hook outside
        # the domain/database dependency boundary.
        super().__init__(copy_value=lambda value: copy_screen_value(value), evidence=screen_reads)


def share_read(method: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    parameters = signature(method)

    @wraps(method)
    async def wrapped(self: Any, *args: Any, **kwargs: Any) -> Any:
        arguments = parameters.bind(self, *args, **kwargs)
        arguments.apply_defaults()
        key = (method.__name__, json.dumps(
            {name: value for name, value in arguments.arguments.items() if name != "self"},
            sort_keys=True, allow_nan=False,
        ))
        return await self._shared_reads.run(key, lambda: method(self, *args, **kwargs))

    return wrapped
