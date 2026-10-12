"""Pure rules for historical values; availability never certifies completeness."""
from collections.abc import Iterable
from math import isfinite


def historical_number(value: object) -> float | None:
    if value is None or str(value).strip() in ("", "NA", "N/A", "—"):
        return None
    try:
        result = float(str(value))
    except ValueError:
        return None
    return result if isfinite(result) else None


def confirmed_average(points: object, games: object, expected_games: object) -> float | None:
    total, played, expected = map(historical_number, (points, games, expected_games))
    if total is None or total < 0 or played is None or played <= 0 or played != expected:
        return None
    return total / played


def unique_jersey(values: Iterable[object]) -> str | None:
    numbers = {str(v).strip() for v in values if v is not None and str(v).strip() not in
               ("", "NA", "N/A", "—", "None")}
    if len(numbers) != 1:
        return None
    number = next(iter(numbers))
    return number if number.isdigit() and len(number) <= 2 else None
