"""Inline execution of the application's explicitly audited pure predicates."""
from typing import Any

from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData, CallbackQueryFilter
from aiogram.types import CallbackQuery
from aiogram.utils.magic_filter import MagicFilter


class InlineMagicFilter(Filter):
    """Keep MagicFilter results while avoiding the worker queue for tiny rules.

    Use only for pure field/string predicates, without arbitrary func/cast
    callbacks. Blocking or user-supplied synchronous filters keep aiogram's
    normal execution path.
    """

    def __init__(self, rule: MagicFilter, *, callback_prefixes=None, callback_exact=()) -> None:
        self.rule = rule
        # Explicit necessary conditions for audited legacy wire contracts.
        # The original predicate still decides whether a handler accepts a value.
        self.callback_prefixes = callback_prefixes
        self.callback_exact = callback_exact

    async def __call__(self, event: Any) -> Any:
        return self.rule.resolve(event)


class TypedCallbackPrefixGate(Filter):
    """Skip unrelated typed handlers without evaluating their individual rules.

    A prefix is only a necessary condition: original validation/rules still run.
    Legacy handlers, custom unpackers and child routers keep unrestricted routing.
    """

    def __init__(self, observer):
        self.observer = observer
        self.count = -1
        self.prefixes = None
        self.exact = frozenset()

    def refresh(self):
        from bot.keyboards.callback_cache import CachedCallbackData

        prefixes, exact = set(), set()
        self.count = len(self.observer.handlers)
        for handler in self.observer.handlers:
            typed = next((item.callback for item in handler.filters or []
                          if type(item.callback) is CallbackQueryFilter), None)
            if typed is None:
                legacy = next((item.callback for item in handler.filters or []
                               if type(item.callback) is InlineMagicFilter
                               and item.callback.callback_prefixes is not None), None)
                if legacy is not None:
                    prefixes.update(legacy.callback_prefixes)
                    exact.update(legacy.callback_exact)
                    continue
                self.prefixes = None
                return
            cls = typed.callback_data
            unpack = getattr(cls.unpack, '__func__', None)
            if (unpack not in (CallbackData.unpack.__func__, CachedCallbackData.unpack.__func__)
                    or (unpack is CachedCallbackData.unpack.__func__
                        and getattr(cls._unpack_original, '__func__', None)
                        is not CachedCallbackData._unpack_original.__func__)):
                self.prefixes = None
                return
            if cls.model_fields:
                prefixes.add(cls.__prefix__ + cls.__separator__)
            else:
                exact.add(cls.__prefix__)
        self.prefixes = tuple(sorted(prefixes))
        self.exact = frozenset(exact)

    def accepts(self, query):
        if self.observer.router.sub_routers:
            return True
        if self.count != len(self.observer.handlers):
            self.refresh()
        if self.prefixes is None:
            return True
        return (isinstance(query, CallbackQuery) and isinstance(query.data, str)
                and (query.data in self.exact or query.data.startswith(self.prefixes)))

    async def __call__(self, query):
        return self.accepts(query)


def install_callback_prefix_gates(routers):
    """Compile once after registration; repeated setup never stacks filters."""
    for router in routers:
        observer = router.callback_query
        gate = getattr(observer, '_nba_typed_prefix_gate', None)
        if gate is not None:
            gate.refresh()
            continue
        if not observer.handlers or router.sub_routers:
            continue
        gate = TypedCallbackPrefixGate(observer)
        gate.refresh()
        if gate.prefixes is not None:
            observer.filter(gate)
            observer._nba_typed_prefix_gate = gate
