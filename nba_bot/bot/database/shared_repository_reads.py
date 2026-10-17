"""Coalesce overlapping file-reader operations without retaining any facts."""
from collections.abc import Awaitable, Callable
from functools import wraps
from inspect import signature
import json
from weakref import WeakKeyDictionary
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine

from bot.database.read_session import ShortReadSession
from bot.domain.pending_reads import PendingReads

_groups: WeakKeyDictionary[AsyncEngine, PendingReads] = WeakKeyDictionary()


def share_repository_read(method: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    parameters = signature(method)
    repository_name = method.__qualname__.rsplit(".", 1)[0]

    @wraps(method)
    async def wrapped(self: Any, *args: Any, **kwargs: Any) -> Any:
        reader = self.session
        bind = getattr(reader, "bind", None)
        # Transactional sessions must observe their own writes/identity map.
        # An engine-owned supplier cannot borrow a caller's transaction or
        # assume a subclass's constructor/state has the standard contract.
        if (type(reader) is not ShortReadSession or not isinstance(bind, AsyncEngine)
                or bind.url.database in (None, "", ":memory:")
                or ":memory:" in (bind.url.database or "") or bind.url.query.get("mode") == "memory"
                or type(self).__qualname__ != repository_name or type(self).__module__ != method.__module__):
            return await method(self, *args, **kwargs)
        try:
            arguments = parameters.bind(self, *args, **kwargs)
            arguments.apply_defaults()
            encoded = json.dumps({name: value for name, value in arguments.arguments.items() if name != "self"},
                                 sort_keys=True, allow_nan=False)
        except (TypeError, ValueError):
            return await method(self, *args, **kwargs)
        group = _groups.get(bind)
        if group is None:
            group = _groups[bind] = PendingReads()
        key = (method.__module__, method.__qualname__, encoded)

        async def read() -> Any:
            # This facade outlives individual waiters and holds no lease across
            # repository awaits. PendingReads returns an independent value and
            # preserves errors and cancellation semantics. Repository reads
            # have no service/UI evidence context.
            async with ShortReadSession(bind=bind, expire_on_commit=False, autoflush=False,
                                        info={'native_reads': reader.info.get('native_reads', True)}) as owned:
                return await method(type(self)(owned), *args, **kwargs)

        return await group.run(key, read)

    return wrapped
