"""Season-relative descriptions; no transport, storage or player-wide verdicts."""

from collections.abc import Mapping, Sequence
from math import isfinite

ROLE_METRICS = frozenset({"GP", "MIN", "USG%", "FGA", "3PA", "FTA", "3PAr", "FTr"})
LOWER_IS_BETTER = frozenset({"Defensive Rating", "TOV%"})


def derived_observation(code: str, fields: Mapping[str, float | None]) -> float | None:
    """Ratios use unrounded components; missing fields never become zero."""

    def ratio(numerator: float | None, denominator: float | None) -> float | None:
        return (
            numerator / denominator
            if numerator is not None and denominator is not None and denominator > 0
            else None
        )

    pts, fg, fga, three, three_a, ft, fta = (
        fields.get(k)
        for k in (
            "points",
            "field_goals",
            "field_goal_attempts",
            "three_pointers",
            "three_point_attempts",
            "free_throws",
            "free_throw_attempts",
        )
    )
    if code == "TS%":
        return ratio(
            pts, 2 * (fga + 0.44 * fta) if fga is not None and fta is not None else None
        )
    if code == "eFG%":
        return ratio(
            fg + 0.5 * three if fg is not None and three is not None else None, fga
        )
    if code == "3PAr":
        return ratio(three_a, fga)
    if code == "FTr":
        return ratio(fta, fga)
    if code == "AST/TOV":
        return ratio(fields.get("assists"), fields.get("turnovers"))
    if code == "Stocks":
        steals, blocks = fields.get("steals"), fields.get("blocks")
        return ratio(
            steals + blocks if steals is not None and blocks is not None else None,
            fields.get("games"),
        )
    if code == "GmSc":
        coefficients = {
            "points": 1.0,
            "field_goals": 0.4,
            "field_goal_attempts": -0.7,
            "free_throw_attempts": -0.4,
            "free_throws": 0.4,
            "offensive_rebounds": 0.7,
            "defensive_rebounds": 0.3,
            "steals": 1.0,
            "assists": 0.7,
            "blocks": 0.7,
            "personal_fouls": -0.4,
            "turnovers": -1.0,
        }
        if any(fields.get(k) is None for k in coefficients):
            return None
        return ratio(
            sum(
                v * coefficients[k]
                for k in coefficients
                if (v := fields.get(k)) is not None
            ),
            fields.get("games"),
        )
    return None


def quartiles(
    values: Sequence[float | None], minimum: int = 20
) -> tuple[float, float] | None:
    """Require a complete qualified cohort and interpolate empirical quartiles."""
    if len(values) < minimum or any(v is None or not isfinite(v) for v in values):
        return None
    ordered = sorted(v for v in values if v is not None)

    def percentile(fraction: float) -> float:
        index = (len(ordered) - 1) * fraction
        lower = int(index)
        upper = min(lower + 1, len(ordered) - 1)
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)

    return percentile(0.25), percentile(0.75)


def metric_band(
    code: str, value: float | None, reference: Mapping[str, float | None]
) -> str:
    """Boundary equality is average; absent evidence yields no interpretation."""
    low, high = reference.get("q25"), reference.get("q75")
    if (
        value is None
        or low is None
        or high is None
        or not all(map(isfinite, (value, low, high)))
        or low > high
    ):
        return ""
    level = -1 if value < low else 1 if value > high else 0
    if code in ROLE_METRICS:
        return {-1: "Низкая нагрузка", 0: "Средняя нагрузка", 1: "Высокая нагрузка"}[
            level
        ]
    if code in {"PF", "TOV"}:
        return {-1: "Меньше среднего", 0: "Средний уровень", 1: "Больше среднего"}[
            level
        ]
    if code in LOWER_IS_BETTER:
        level = -level
    return {-1: "Ниже среднего", 0: "Средний уровень", 1: "Выше среднего"}[level]
