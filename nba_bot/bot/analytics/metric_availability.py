"""Evidence-based NBA metric availability; existing values always take precedence.

Recording boundaries: https://www.nba.com/stats/help/faq
Team estimates: https://www.sports-reference.com/blog/2013/12/estimating-pace-and-per-possession-ratings-1951-1973/
Never infer an era boundary merely from a missing archive row.
"""
from enum import Enum


class MetricAvailability(str, Enum):
    AVAILABLE = "available"
    PARTIAL = "partial"
    NOT_RECORDED = "not_recorded"
    MISSING = "missing_archive"
    NOT_APPLICABLE = "not_applicable"


NBA_RECORDING_START = {
    "reb_per_game": 1950, "min_per_game": 1951,
    "stl_per_game": 1973, "blk_per_game": 1973,
    "oreb_per_game": 1973, "dreb_per_game": 1973,
    "tov_per_game": 1977,
    "fg3m_per_game": 1979, "fg3a_per_game": 1979, "fg3_pct": 1979,
    "three_point_attempt_rate": 1979,
    "stocks_per_game": 1973,
    "game_score": 1977, "ast_to_tov_ratio": 1977, "usage_pct": 1977,
}


def availability(metric, season, value, *, partial=False):
    if value is not None:
        return MetricAvailability.PARTIAL if partial else MetricAvailability.AVAILABLE
    try:
        year = int((season or "")[:4])
    except ValueError:
        return MetricAvailability.MISSING
    first = NBA_RECORDING_START.get(metric)
    if first is not None and year < first:
        return MetricAvailability.NOT_RECORDED
    return MetricAvailability.MISSING


def missing_metric_text(metric, season, value=None):
    status = availability(metric, season, value)
    if status == MetricAvailability.NOT_RECORDED:
        first = NBA_RECORDING_START[metric]
        return f"не учитывалось в NBA; учет с {first}–{(first + 1) % 100:02d}"
    return "нет записи в архиве"


def historical_ratings_absence(season: str) -> str:
    try:
        early = int(season[:4]) < 1973
    except (ValueError, TypeError):
        early = False
    if early:
        return ("В эту эпоху полного учета исходных данных для расчета владений не было. "
                "Подтвержденных ретроспективных оценок ORTG/DRTG для этого сезона в архиве нет.")
    return "Подтвержденные ORTG/DRTG для выбранного сезона отсутствуют в архиве."
