"""Inline execution of the application's explicitly audited pure predicates."""
from typing import Any

from aiogram.filters import Filter
from aiogram.utils.magic_filter import MagicFilter


class InlineMagicFilter(Filter):
    """Keep MagicFilter results while avoiding the worker queue for tiny rules.

    Use only for pure field/string predicates, without arbitrary func/cast
    callbacks. Blocking or user-supplied synchronous filters keep aiogram's
    normal execution path.
    """

    def __init__(self, rule: MagicFilter) -> None:
        self.rule = rule

    async def __call__(self, event: Any) -> Any:
        return self.rule.resolve(event)
