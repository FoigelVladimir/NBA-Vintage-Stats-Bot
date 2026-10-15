"""Copy screen data with independent mutable state and standard fallback hooks."""
from copy import deepcopy
from functools import lru_cache
from typing import Any

from pydantic import BaseModel

_ATOMS = frozenset((type(None), str, int, float, bool, bytes))


@lru_cache(maxsize=128)
def _copyable_model(kind: type[BaseModel]) -> bool:
    """Cache static DTO definitions only, never a model instance or its data."""
    return bool(issubclass(kind, BaseModel) and kind.__module__.startswith("bot.schemas.")
                and kind.model_config.get("frozen") and not kind.__private_attributes__
                and kind.model_copy is BaseModel.model_copy
                and kind.__copy__ is BaseModel.__copy__ and kind.__deepcopy__ is BaseModel.__deepcopy__)


def copy_screen_value(value: Any, memo: dict[int, Any] | None = None) -> Any:
    kind = type(value)
    if kind in _ATOMS:
        return value
    if memo is None:
        memo = {}
    existing = memo.get(id(value))
    if existing is not None:
        return existing
    result: Any
    if kind is dict:
        result = {}
        memo[id(value)] = result
        for key, item in value.items():
            result[key if type(key) in _ATOMS else copy_screen_value(key, memo)] = (
                item if type(item) in _ATOMS else copy_screen_value(item, memo))
        return result
    if kind is list:
        result = []
        memo[id(value)] = result
        result.extend(item if type(item) in _ATOMS else copy_screen_value(item, memo) for item in value)
        return result
    if kind is frozenset and all(type(item) in _ATOMS for item in value):
        return value
    if isinstance(value, BaseModel) and _copyable_model(type(value)) and value.model_extra is None:
        # model_copy creates new field-set state. Copy containers recursively;
        # do not revalidate or mark previously defaulted fields as explicitly set.
        result = value.model_copy()
        memo[id(value)] = result
        body = vars(result)
        memo[id(vars(value))] = body
        for key, item in vars(value).items():
            if type(item) not in _ATOMS:
                body[key] = copy_screen_value(item, memo)
        return result
    # Tuple cycles, custom objects/hooks, extra/private model state and models
    # outside the application's frozen DTOs retain stdlib deepcopy semantics.
    return deepcopy(value, memo)
