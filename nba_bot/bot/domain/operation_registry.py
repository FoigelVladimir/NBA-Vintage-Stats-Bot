"""Explicit operation catalogs with duplicate and completeness checks."""

from collections.abc import Iterable, Set
from typing import TypeVar

Handler = TypeVar("Handler")


def build_operation_registry(
    entries: Iterable[tuple[str, Handler]], *, required: Set[str]
) -> dict[str, Handler]:
    """Build a catalog only when every declared operation has one handler."""
    result: dict[str, Handler] = {}
    for name, handler in entries:
        if name in result:
            raise ValueError(f"duplicate operation: {name}")
        result[name] = handler
    if result.keys() != required:
        missing = sorted(required - result.keys())
        extra = sorted(result.keys() - required)
        raise ValueError(
            f"operation catalog mismatch: missing={missing}, extra={extra}"
        )
    return result
