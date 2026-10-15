"""Bounded cache of validated immutable callback strings, never markup or facts."""
from functools import lru_cache
from typing import Self, cast

from aiogram.filters.callback_data import CallbackData
from pydantic import BaseModel


@lru_cache(maxsize=4096)
def _packed(callback_type: type[CallbackData], parameters: tuple[tuple[str, type, object], ...]) -> str:
    return callback_type(**{name: value for name, _, value in parameters}).pack()


def pack_callback(callback_type: type[CallbackData], **values: object) -> str:
    # Preserve normal validation for unusual/unhashable caller values. Errors
    # from construction or pack are never cached by lru_cache.
    if any(type(value) not in (str, int, bool, type(None)) for value in values.values()):
        return callback_type(**values).pack()
    return _packed(callback_type, tuple((name, type(value), value) for name, value in values.items()))


class _Uncacheable(Exception):
    def __init__(self, value: CallbackData):
        self.value = value


@lru_cache(maxsize=4096)
def _parsed(callback_type: type["CachedCallbackData"], value: str) -> "CachedCallbackData":
    parsed = callback_type._unpack_original(value)
    if (parsed.model_extra is not None or callback_type.__private_attributes__
            or callback_type.model_copy is not BaseModel.model_copy
            or callback_type.__copy__ is not BaseModel.__copy__
            or any(type(item) not in (str, int, bool, float, type(None)) for item in vars(parsed).values())):
        # An exception is not retained by lru_cache. Return this fresh model
        # without re-running validators or storing mutable/private state.
        raise _Uncacheable(parsed)
    return parsed


class CachedCallbackData(CallbackData, prefix="_cache_base"):
    """Same wire/filter contract with a fresh model on each successful parse."""

    @classmethod
    def _unpack_original(cls, value: str) -> Self:
        return super().unpack(value)

    @classmethod
    def unpack(cls, value: str) -> Self:
        if type(value) is not str or not cls.__module__.startswith("bot.keyboards."):
            return cls._unpack_original(value)
        try:
            parsed = _parsed(cls, value)
        except _Uncacheable as uncached:
            return cast(Self, uncached.value)
        return cast(Self, parsed.model_copy())
