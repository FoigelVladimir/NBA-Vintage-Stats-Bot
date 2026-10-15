"""Validated control templates; every caller owns fresh Telegram models."""
from collections.abc import Callable
from functools import lru_cache, wraps
from typing import Any, ParamSpec, cast

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

_ATOMS = frozenset((str, int, bool, float, type(None)))
P = ParamSpec("P")


class _Uncacheable(Exception):
    def __init__(self, value: InlineKeyboardButton | InlineKeyboardMarkup):
        self.value = value


def _plain_state(value: InlineKeyboardButton | InlineKeyboardMarkup) -> bool:
    # aiogram's private Bot context must never escape into a cached template.
    return not value.model_extra and all(
        item is None for item in (value.__pydantic_private__ or {}).values())


def _plain_button(value: InlineKeyboardButton) -> bool:
    return (type(value) is InlineKeyboardButton and _plain_state(value)
            and all(type(item) in _ATOMS for item in vars(value).values()))


@lru_cache(maxsize=4096)
def _button_template(parameters: tuple[tuple[str, type, Any], ...]) -> InlineKeyboardButton:
    value = InlineKeyboardButton(**{name: item for name, _, item in parameters})
    if not _plain_button(value):
        raise _Uncacheable(value)
    return value


def make_button(**values: Any) -> InlineKeyboardButton:
    if any(type(item) not in _ATOMS for item in values.values()):
        return InlineKeyboardButton(**values)
    try:
        template = _button_template(tuple((name, type(item), item) for name, item in values.items()))
    except _Uncacheable as uncached:
        return cast(InlineKeyboardButton, uncached.value)
    # Pydantic copies __dict__, fields_set, extra and the private-state dict.
    # Eligibility above proves every public value and private value immutable.
    return template.model_copy()


def cache_markup(function: Callable[P, InlineKeyboardMarkup]) -> Callable[P, InlineKeyboardMarkup]:
    """Use only on builders depending solely on their primitive arguments."""
    @lru_cache(maxsize=256)
    def template(args: tuple[tuple[type, Any], ...], kwargs: tuple[tuple[str, type, Any], ...]) -> InlineKeyboardMarkup:
        value = function(*(item for _, item in args), **{name: item for name, _, item in kwargs})
        if (type(value) is not InlineKeyboardMarkup or not _plain_state(value)
                or any(key != "inline_keyboard" and type(item) not in _ATOMS
                       for key, item in vars(value).items())
                or any(not _plain_button(button) for row in value.inline_keyboard for button in row)):
            raise _Uncacheable(value)
        return value

    @wraps(function)
    def wrapped(*args: P.args, **kwargs: P.kwargs) -> InlineKeyboardMarkup:
        if any(type(item) not in _ATOMS for item in (*args, *kwargs.values())):
            return function(*args, **kwargs)
        try:
            value = template(tuple((type(item), item) for item in args),
                             tuple((name, type(item), item) for name, item in kwargs.items()))
        except _Uncacheable as uncached:
            return cast(InlineKeyboardMarkup, uncached.value)
        return value.model_copy(update={"inline_keyboard": [
            [button.model_copy() for button in row] for row in value.inline_keyboard]})

    return wrapped
