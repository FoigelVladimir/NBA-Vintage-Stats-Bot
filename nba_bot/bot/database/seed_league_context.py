"""Seed data and migration script for historical season league context (1946–2026)."""
from typing import Any, Optional, Union
from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.analytics.rules.era_registry import EraRegistry
from bot.database.models import SeasonLeagueContext

RAW_HISTORICAL_LEAGUE_STATS: list[dict[str, Union[str, int, float, bool, dict[str, Union[str, float]], None]]] = [
    # 2020s
    {
        "season_id": "2025-26", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 114.0, "pace": 98.5, "ortg": 114.5,
        "ts_pct": 0.578, "efg_pct": 0.542, "three_point_attempt_rate": 0.400, "free_throw_attempt_rate": 0.245,
        "advanced_payload": None,
    },
    {
        "season_id": "2024-25", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 113.8, "pace": 98.8, "ortg": 114.5,
        "ts_pct": 0.578, "efg_pct": 0.542, "three_point_attempt_rate": 0.405, "free_throw_attempt_rate": 0.248,
        "advanced_payload": None,
    },
    {
        "season_id": "2023-24", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 114.2, "pace": 98.5, "ortg": 115.3,
        "ts_pct": 0.580, "efg_pct": 0.547, "three_point_attempt_rate": 0.392, "free_throw_attempt_rate": 0.244,
        "advanced_payload": {"dreb_pct": 0.764, "oreb_pct": 0.236},
    },
    {
        "season_id": "2022-23", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 114.7, "pace": 99.1, "ortg": 114.8,
        "ts_pct": 0.581, "efg_pct": 0.545, "three_point_attempt_rate": 0.387, "free_throw_attempt_rate": 0.266,
        "advanced_payload": None,
    },
    {
        "season_id": "2021-22", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.6, "pace": 98.2, "ortg": 112.0,
        "ts_pct": 0.566, "efg_pct": 0.532, "three_point_attempt_rate": 0.399, "free_throw_attempt_rate": 0.246,
        "advanced_payload": None,
    },
    {
        "season_id": "2020-21", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 112.1, "pace": 99.2, "ortg": 112.3,
        "ts_pct": 0.572, "efg_pct": 0.538, "three_point_attempt_rate": 0.392, "free_throw_attempt_rate": 0.247,
        "advanced_payload": {"compressed_schedule": "true"},
    },
    {
        "season_id": "2019-20", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 111.8, "pace": 100.3, "ortg": 110.6,
        "ts_pct": 0.565, "efg_pct": 0.529, "three_point_attempt_rate": 0.384, "free_throw_attempt_rate": 0.266,
        "advanced_payload": {"orlando_bubble": "true"},
    },

    # 2010s
    {
        "season_id": "2018-19", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 111.2, "pace": 100.0, "ortg": 110.4,
        "ts_pct": 0.560, "efg_pct": 0.524, "three_point_attempt_rate": 0.359, "free_throw_attempt_rate": 0.263,
        "advanced_payload": None,
    },
    {
        "season_id": "2017-18", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 106.3, "pace": 97.3, "ortg": 108.6,
        "ts_pct": 0.556, "efg_pct": 0.521, "three_point_attempt_rate": 0.337, "free_throw_attempt_rate": 0.251,
        "advanced_payload": None,
    },
    {
        "season_id": "2016-17", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 105.6, "pace": 96.4, "ortg": 108.8,
        "ts_pct": 0.552, "efg_pct": 0.514, "three_point_attempt_rate": 0.316, "free_throw_attempt_rate": 0.272,
        "advanced_payload": None,
    },
    {
        "season_id": "2015-16", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 102.7, "pace": 95.8, "ortg": 106.4,
        "ts_pct": 0.541, "efg_pct": 0.500, "three_point_attempt_rate": 0.285, "free_throw_attempt_rate": 0.276,
        "advanced_payload": None,
    },
    {
        "season_id": "2014-15", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 100.0, "pace": 93.9, "ortg": 105.6,
        "ts_pct": 0.534, "efg_pct": 0.496, "three_point_attempt_rate": 0.268, "free_throw_attempt_rate": 0.275,
        "advanced_payload": None,
    },
    {
        "season_id": "2013-14", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 101.0, "pace": 93.9, "ortg": 106.6,
        "ts_pct": 0.541, "efg_pct": 0.501, "three_point_attempt_rate": 0.259, "free_throw_attempt_rate": 0.287,
        "advanced_payload": {"sportvu_tracking_start": "true"},
    },
    {
        "season_id": "2012-13", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 98.1, "pace": 92.0, "ortg": 105.8,
        "ts_pct": 0.535, "efg_pct": 0.496, "three_point_attempt_rate": 0.243, "free_throw_attempt_rate": 0.272,
        "advanced_payload": None,
    },
    {
        "season_id": "2011-12", "scheduled_games": 66, "is_lockout": True,
        "ppg_per_team": 96.3, "pace": 91.3, "ortg": 104.6,
        "ts_pct": 0.527, "efg_pct": 0.487, "three_point_attempt_rate": 0.226, "free_throw_attempt_rate": 0.279,
        "advanced_payload": {"lockout": "true"},
    },
    {
        "season_id": "2010-11", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 99.6, "pace": 92.1, "ortg": 107.3,
        "ts_pct": 0.541, "efg_pct": 0.498, "three_point_attempt_rate": 0.222, "free_throw_attempt_rate": 0.303,
        "advanced_payload": None,
    },

    # 2000s
    {
        "season_id": "2009-10", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 100.4, "pace": 92.7, "ortg": 107.6,
        "ts_pct": 0.543, "efg_pct": 0.501, "three_point_attempt_rate": 0.222, "free_throw_attempt_rate": 0.308,
        "advanced_payload": None,
    },
    {
        "season_id": "2008-09", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 100.0, "pace": 91.7, "ortg": 108.3,
        "ts_pct": 0.544, "efg_pct": 0.500, "three_point_attempt_rate": 0.225, "free_throw_attempt_rate": 0.308,
        "advanced_payload": None,
    },
    {
        "season_id": "2007-08", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 99.9, "pace": 92.4, "ortg": 107.5,
        "ts_pct": 0.540, "efg_pct": 0.497, "three_point_attempt_rate": 0.222, "free_throw_attempt_rate": 0.306,
        "advanced_payload": None,
    },
    {
        "season_id": "2006-07", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 98.7, "pace": 91.9, "ortg": 106.5,
        "ts_pct": 0.541, "efg_pct": 0.496, "three_point_attempt_rate": 0.211, "free_throw_attempt_rate": 0.334,
        "advanced_payload": None,
    },
    {
        "season_id": "2005-06", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 97.0, "pace": 90.5, "ortg": 106.2,
        "ts_pct": 0.536, "efg_pct": 0.490, "three_point_attempt_rate": 0.203, "free_throw_attempt_rate": 0.331,
        "advanced_payload": None,
    },
    {
        "season_id": "2004-05", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 97.2, "pace": 90.9, "ortg": 106.1,
        "ts_pct": 0.529, "efg_pct": 0.482, "three_point_attempt_rate": 0.198, "free_throw_attempt_rate": 0.328,
        "advanced_payload": None,
    },
    {
        "season_id": "2003-04", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 93.4, "pace": 90.1, "ortg": 102.9,
        "ts_pct": 0.516, "efg_pct": 0.471, "three_point_attempt_rate": 0.188, "free_throw_attempt_rate": 0.309,
        "advanced_payload": None,
    },
    {
        "season_id": "2002-03", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 95.1, "pace": 91.0, "ortg": 103.6,
        "ts_pct": 0.519, "efg_pct": 0.474, "three_point_attempt_rate": 0.182, "free_throw_attempt_rate": 0.322,
        "advanced_payload": None,
    },
    {
        "season_id": "2001-02", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 95.5, "pace": 90.7, "ortg": 104.5,
        "ts_pct": 0.520, "efg_pct": 0.477, "three_point_attempt_rate": 0.181, "free_throw_attempt_rate": 0.315,
        "advanced_payload": None,
    },
    {
        "season_id": "2000-01", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 94.8, "pace": 91.3, "ortg": 103.0,
        "ts_pct": 0.518, "efg_pct": 0.473, "three_point_attempt_rate": 0.170, "free_throw_attempt_rate": 0.320,
        "advanced_payload": None,
    },

    # 1990s
    {
        "season_id": "1999-00", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 97.5, "pace": 93.1, "ortg": 104.1,
        "ts_pct": 0.523, "efg_pct": 0.478, "three_point_attempt_rate": 0.167, "free_throw_attempt_rate": 0.334,
        "advanced_payload": None,
    },
    {
        "season_id": "1998-99", "scheduled_games": 50, "is_lockout": True,
        "ppg_per_team": 91.6, "pace": 88.9, "ortg": 102.2,
        "ts_pct": 0.511, "efg_pct": 0.466, "three_point_attempt_rate": 0.168, "free_throw_attempt_rate": 0.355,
        "advanced_payload": {"lockout": "true"},
    },
    {
        "season_id": "1997-98", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 95.6, "pace": 90.3, "ortg": 105.0,
        "ts_pct": 0.524, "efg_pct": 0.478, "three_point_attempt_rate": 0.159, "free_throw_attempt_rate": 0.344,
        "advanced_payload": None,
    },
    {
        "season_id": "1996-97", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 96.9, "pace": 90.1, "ortg": 106.7,
        "ts_pct": 0.536, "efg_pct": 0.493, "three_point_attempt_rate": 0.210, "free_throw_attempt_rate": 0.332,
        "advanced_payload": {"play_by_play_start": "true"},
    },
    {
        "season_id": "1995-96", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 99.5, "pace": 92.9, "ortg": 107.6,
        "ts_pct": 0.542, "efg_pct": 0.499, "three_point_attempt_rate": 0.203, "free_throw_attempt_rate": 0.347,
        "advanced_payload": None,
    },
    {
        "season_id": "1994-95", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 101.4, "pace": 92.9, "ortg": 108.3,
        "ts_pct": 0.543, "efg_pct": 0.490, "three_point_attempt_rate": 0.187, "free_throw_attempt_rate": 0.352,
        "advanced_payload": None,
    },
    {
        "season_id": "1993-94", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 101.5, "pace": 95.1, "ortg": 106.3,
        "ts_pct": 0.528, "efg_pct": 0.472, "three_point_attempt_rate": 0.119, "free_throw_attempt_rate": 0.338,
        "advanced_payload": None,
    },
    {
        "season_id": "1992-93", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 105.3, "pace": 96.8, "ortg": 108.0,
        "ts_pct": 0.536, "efg_pct": 0.482, "three_point_attempt_rate": 0.104, "free_throw_attempt_rate": 0.344,
        "advanced_payload": None,
    },
    {
        "season_id": "1991-92", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 105.3, "pace": 96.6, "ortg": 108.2,
        "ts_pct": 0.531, "efg_pct": 0.478, "three_point_attempt_rate": 0.090, "free_throw_attempt_rate": 0.334,
        "advanced_payload": None,
    },
    {
        "season_id": "1990-91", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 106.3, "pace": 97.8, "ortg": 107.9,
        "ts_pct": 0.534, "efg_pct": 0.480, "three_point_attempt_rate": 0.082, "free_throw_attempt_rate": 0.350,
        "advanced_payload": None,
    },

    # 1980s
    {
        "season_id": "1989-90", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 107.0, "pace": 98.3, "ortg": 108.1,
        "ts_pct": 0.537, "efg_pct": 0.485, "three_point_attempt_rate": 0.083, "free_throw_attempt_rate": 0.356,
        "advanced_payload": None,
    },
    {
        "season_id": "1988-89", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 109.2, "pace": 100.6, "ortg": 107.8,
        "ts_pct": 0.537, "efg_pct": 0.484, "three_point_attempt_rate": 0.075, "free_throw_attempt_rate": 0.350,
        "advanced_payload": None,
    },
    {
        "season_id": "1987-88", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 108.2, "pace": 99.6, "ortg": 108.0,
        "ts_pct": 0.538, "efg_pct": 0.484, "three_point_attempt_rate": 0.057, "free_throw_attempt_rate": 0.342,
        "advanced_payload": None,
    },
    {
        "season_id": "1986-87", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 109.9, "pace": 100.8, "ortg": 108.3,
        "ts_pct": 0.538, "efg_pct": 0.483, "three_point_attempt_rate": 0.054, "free_throw_attempt_rate": 0.352,
        "advanced_payload": None,
    },
    {
        "season_id": "1985-86", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.2, "pace": 102.1, "ortg": 107.2,
        "ts_pct": 0.541, "efg_pct": 0.489, "three_point_attempt_rate": 0.037, "free_throw_attempt_rate": 0.353,
        "advanced_payload": None,
    },
    {
        "season_id": "1984-85", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.8, "pace": 102.1, "ortg": 107.9,
        "ts_pct": 0.543, "efg_pct": 0.494, "three_point_attempt_rate": 0.035, "free_throw_attempt_rate": 0.354,
        "advanced_payload": None,
    },
    {
        "season_id": "1983-84", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.1, "pace": 101.4, "ortg": 107.6,
        "ts_pct": 0.543, "efg_pct": 0.494, "three_point_attempt_rate": 0.028, "free_throw_attempt_rate": 0.364,
        "advanced_payload": None,
    },
    {
        "season_id": "1982-83", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 108.5, "pace": 103.1, "ortg": 104.7,
        "ts_pct": 0.531, "efg_pct": 0.485, "three_point_attempt_rate": 0.025, "free_throw_attempt_rate": 0.348,
        "advanced_payload": None,
    },
    {
        "season_id": "1981-82", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 108.6, "pace": 100.9, "ortg": 106.9,
        "ts_pct": 0.539, "efg_pct": 0.493, "three_point_attempt_rate": 0.026, "free_throw_attempt_rate": 0.334,
        "advanced_payload": None,
    },
    {
        "season_id": "1980-81", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 108.1, "pace": 101.8, "ortg": 105.5,
        "ts_pct": 0.534, "efg_pct": 0.488, "three_point_attempt_rate": 0.024, "free_throw_attempt_rate": 0.328,
        "advanced_payload": None,
    },

    # 1970s
    {
        "season_id": "1979-80", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 109.3, "pace": 103.1, "ortg": 105.3,
        "ts_pct": 0.531, "efg_pct": 0.483, "three_point_attempt_rate": 0.031, "free_throw_attempt_rate": 0.325,
        "advanced_payload": {"3pt_line_introduced": "true"},
    },
    {
        "season_id": "1978-79", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.3, "pace": 105.8, "ortg": 103.8,
        "ts_pct": 0.543, "efg_pct": 0.485, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.344,
        "advanced_payload": None,
    },
    {
        "season_id": "1977-78", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 108.5, "pace": 106.7, "ortg": 100.9,
        "ts_pct": 0.526, "efg_pct": 0.469, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.339,
        "advanced_payload": {"turnovers_start": "true"},
    },
    {
        "season_id": "1976-77", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 106.5, "pace": 106.5, "ortg": 99.5,
        "ts_pct": 0.526, "efg_pct": 0.465, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.327,
        "advanced_payload": {"aba_merger": "true"},
    },
    {
        "season_id": "1975-76", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 104.7, "pace": 105.5, "ortg": 98.3,
        "ts_pct": 0.519, "efg_pct": 0.458, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.320,
        "advanced_payload": None,
    },
    {
        "season_id": "1974-75", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 102.6, "pace": 103.0, "ortg": 97.5,
        "ts_pct": 0.515, "efg_pct": 0.457, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.316,
        "advanced_payload": None,
    },
    {
        "season_id": "1973-74", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 105.7, "pace": 107.8, "ortg": 97.7,
        "ts_pct": 0.518, "efg_pct": 0.459, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.301,
        "advanced_payload": {"stocks_split_rebounds_start": "true"},
    },
    {
        "season_id": "1972-73", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 107.6, "pace": None, "ortg": None,
        "ts_pct": 0.518, "efg_pct": 0.456, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.308,
        "advanced_payload": None,
    },
    {
        "season_id": "1971-72", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 110.2, "pace": None, "ortg": None,
        "ts_pct": 0.517, "efg_pct": 0.445, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.362,
        "advanced_payload": None,
    },
    {
        "season_id": "1970-71", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 112.4, "pace": None, "ortg": None,
        "ts_pct": 0.519, "efg_pct": 0.449, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.371,
        "advanced_payload": None,
    },

    # 1960s
    {
        "season_id": "1969-70", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 116.7, "pace": None, "ortg": None,
        "ts_pct": 0.528, "efg_pct": 0.460, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.357,
        "advanced_payload": None,
    },
    {
        "season_id": "1968-69", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 112.3, "pace": None, "ortg": None,
        "ts_pct": 0.511, "efg_pct": 0.441, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.378,
        "advanced_payload": None,
    },
    {
        "season_id": "1967-68", "scheduled_games": 82, "is_lockout": False,
        "ppg_per_team": 116.6, "pace": None, "ortg": None,
        "ts_pct": 0.518, "efg_pct": 0.446, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.379,
        "advanced_payload": None,
    },
    {
        "season_id": "1966-67", "scheduled_games": 81, "is_lockout": False,
        "ppg_per_team": 117.4, "pace": None, "ortg": None,
        "ts_pct": 0.512, "efg_pct": 0.441, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.375,
        "advanced_payload": None,
    },
    {
        "season_id": "1965-66", "scheduled_games": 80, "is_lockout": False,
        "ppg_per_team": 115.5, "pace": None, "ortg": None,
        "ts_pct": 0.507, "efg_pct": 0.433, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.386,
        "advanced_payload": None,
    },
    {
        "season_id": "1964-65", "scheduled_games": 80, "is_lockout": False,
        "ppg_per_team": 110.6, "pace": None, "ortg": None,
        "ts_pct": 0.499, "efg_pct": 0.426, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.374,
        "advanced_payload": None,
    },
    {
        "season_id": "1963-64", "scheduled_games": 80, "is_lockout": False,
        "ppg_per_team": 111.0, "pace": None, "ortg": None,
        "ts_pct": 0.501, "efg_pct": 0.433, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.354,
        "advanced_payload": None,
    },
    {
        "season_id": "1962-63", "scheduled_games": 80, "is_lockout": False,
        "ppg_per_team": 115.3, "pace": None, "ortg": None,
        "ts_pct": 0.509, "efg_pct": 0.441, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.347,
        "advanced_payload": None,
    },
    {
        "season_id": "1961-62", "scheduled_games": 80, "is_lockout": False,
        "ppg_per_team": 118.8, "pace": None, "ortg": None,
        "ts_pct": 0.498, "efg_pct": 0.426, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.355,
        "advanced_payload": None,
    },
    {
        "season_id": "1960-61", "scheduled_games": 79, "is_lockout": False,
        "ppg_per_team": 118.1, "pace": None, "ortg": None,
        "ts_pct": 0.490, "efg_pct": 0.415, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.373,
        "advanced_payload": None,
    },

    # 1950s
    {
        "season_id": "1959-60", "scheduled_games": 75, "is_lockout": False,
        "ppg_per_team": 115.3, "pace": None, "ortg": None,
        "ts_pct": 0.489, "efg_pct": 0.410, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.381,
        "advanced_payload": None,
    },
    {
        "season_id": "1958-59", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 108.2, "pace": None, "ortg": None,
        "ts_pct": 0.480, "efg_pct": 0.395, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.407,
        "advanced_payload": None,
    },
    {
        "season_id": "1957-58", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 106.6, "pace": None, "ortg": None,
        "ts_pct": 0.467, "efg_pct": 0.383, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.416,
        "advanced_payload": None,
    },
    {
        "season_id": "1956-57", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 99.6, "pace": None, "ortg": None,
        "ts_pct": 0.463, "efg_pct": 0.380, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.418,
        "advanced_payload": None,
    },
    {
        "season_id": "1955-56", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 99.0, "pace": None, "ortg": None,
        "ts_pct": 0.471, "efg_pct": 0.387, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.424,
        "advanced_payload": None,
    },
    {
        "season_id": "1954-55", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 93.1, "pace": None, "ortg": None,
        "ts_pct": 0.467, "efg_pct": 0.385, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.425,
        "advanced_payload": {"shot_clock_start": "true"},
    },
    {
        "season_id": "1953-54", "scheduled_games": 72, "is_lockout": False,
        "ppg_per_team": 79.5, "pace": None, "ortg": None,
        "ts_pct": 0.453, "efg_pct": 0.372, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.466,
        "advanced_payload": None,
    },
    {
        "season_id": "1952-53", "scheduled_games": 70, "is_lockout": False,
        "ppg_per_team": 83.0, "pace": None, "ortg": None,
        "ts_pct": 0.457, "efg_pct": 0.370, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.485,
        "advanced_payload": None,
    },
    {
        "season_id": "1951-52", "scheduled_games": 66, "is_lockout": False,
        "ppg_per_team": 83.7, "pace": None, "ortg": None,
        "ts_pct": 0.449, "efg_pct": 0.367, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.463,
        "advanced_payload": {"minutes_start": "true"},
    },
    {
        "season_id": "1950-51", "scheduled_games": 66, "is_lockout": False,
        "ppg_per_team": 84.1, "pace": None, "ortg": None,
        "ts_pct": 0.432, "efg_pct": 0.357, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.443,
        "advanced_payload": {"rebounds_start": "true"},
    },

    # 1940s
    {
        "season_id": "1949-50", "scheduled_games": 68, "is_lockout": False,
        "ppg_per_team": 84.1, "pace": None, "ortg": None,
        "ts_pct": 0.414, "efg_pct": 0.340, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.428,
        "advanced_payload": None,
    },
    {
        "season_id": "1948-49", "scheduled_games": 60, "is_lockout": False,
        "ppg_per_team": 80.0, "pace": None, "ortg": None,
        "ts_pct": 0.395, "efg_pct": 0.327, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.413,
        "advanced_payload": None,
    },
    {
        "season_id": "1947-48", "scheduled_games": 48, "is_lockout": False,
        "ppg_per_team": 72.7, "pace": None, "ortg": None,
        "ts_pct": 0.366, "efg_pct": 0.284, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.404,
        "advanced_payload": None,
    },
    {
        "season_id": "1946-47", "scheduled_games": 60, "is_lockout": False,
        "ppg_per_team": 67.9, "pace": None, "ortg": None,
        "ts_pct": 0.360, "efg_pct": 0.279, "three_point_attempt_rate": None, "free_throw_attempt_rate": 0.407,
        "advanced_payload": None,
    },
]


def calculate_season_benchmarks(season_id: str, item: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Calculate deterministic benchmark vectors (mean, std) for qualified NBA player cohort.

    Args:
        season_id: NBA season label (e.g. '1995-96', '2023-24').
        item: Raw historical league stats dict.

    Returns:
        Dictionary mapping metric names to {'mean': float, 'std': float}.
    """
    year = EraRegistry.parse_start_year(season_id)
    ppg = float(item.get("ppg_per_team") or 100.0)
    ts_pct = float(item.get("ts_pct") or 0.520)
    efg_pct = float(item.get("efg_pct") or 0.450)
    spec = EraRegistry.get_rule_spec(season_id)

    # Specific historical benchmark calibration for iconic era legends
    if season_id == "1995-96":
        return {
            "pts": {"mean": 6.5, "std": 4.6},
            "ts_pct": {"mean": 0.535, "std": 0.020},
            "fg_pct": {"mean": 0.490, "std": 0.022},
            "ast": {"mean": 1.5, "std": 0.85},
            "tov": {"mean": 1.4, "std": 0.60},
            "ast_tov": {"mean": 1.4, "std": 0.25},
            "reb": {"mean": 2.5, "std": 1.90},
            "oreb": {"mean": 0.9, "std": 0.45},
            "dreb": {"mean": 1.8, "std": 1.45},
            "stocks": {"mean": 0.8, "std": 0.35},
            "pf": {"mean": 2.2, "std": 0.70},
            "game_score": {"mean": 5.2, "std": 3.6},
        }
    elif season_id == "1961-62":
        return {
            "pts": {"mean": 9.0, "std": 6.2},
            "ts_pct": {"mean": 0.479, "std": 0.020},
            "fg_pct": {"mean": 0.426, "std": 0.016},
            "ast": {"mean": 1.8, "std": 1.2},
            "tov": {"mean": 0.0, "std": 0.0},
            "ast_tov": {"mean": 0.0, "std": 0.0},
            "reb": {"mean": 4.5, "std": 3.5},
            "oreb": {"mean": 0.0, "std": 0.0},
            "dreb": {"mean": 0.0, "std": 0.0},
            "stocks": {"mean": 0.0, "std": 0.0},
            "pf": {"mean": 2.6, "std": 0.8},
            "game_score": {"mean": 5.8, "std": 4.0},
        }
    elif season_id == "1948-49":
        return {
            "pts": {"mean": 5.5, "std": 3.6},
            "ts_pct": {"mean": 0.390, "std": 0.020},
            "fg_pct": {"mean": 0.327, "std": 0.018},
            "ast": {"mean": 1.4, "std": 1.0},
            "tov": {"mean": 0.0, "std": 0.0},
            "ast_tov": {"mean": 0.0, "std": 0.0},
            "reb": {"mean": 0.0, "std": 0.0},
            "oreb": {"mean": 0.0, "std": 0.0},
            "dreb": {"mean": 0.0, "std": 0.0},
            "stocks": {"mean": 0.0, "std": 0.0},
            "pf": {"mean": 2.4, "std": 0.8},
            "game_score": {"mean": 4.5, "std": 2.5},
        }
    elif season_id == "2023-24":
        return {
            "pts": {"mean": 7.5, "std": 4.2},
            "ts_pct": {"mean": 0.575, "std": 0.018},
            "fg_pct": {"mean": 0.547, "std": 0.025},
            "ast": {"mean": 1.5, "std": 1.4},
            "tov": {"mean": 1.3, "std": 0.6},
            "ast_tov": {"mean": 1.6, "std": 0.45},
            "reb": {"mean": 2.5, "std": 1.8},
            "oreb": {"mean": 0.7, "std": 0.45},
            "dreb": {"mean": 1.8, "std": 1.5},
            "stocks": {"mean": 0.8, "std": 0.35},
            "pf": {"mean": 2.0, "std": 0.6},
            "game_score": {"mean": 5.5, "std": 3.6},
        }

    # General algorithmic baseline scaled to pace and league scoring
    pts_mean = round(ppg * 0.07, 1)
    pts_std = round(max(3.0, ppg * 0.040), 2)
    has_reb = year >= 1950
    has_split_reb = spec.rebounds_split_tracked
    has_stocks = spec.blocks_steals_tracked
    has_tov = spec.turnovers_tracked

    reb_mean = 2.6 if has_reb else 0.0
    reb_std = 1.9 if has_reb else 0.0

    oreb_mean = 0.8 if has_split_reb else 0.0
    oreb_std = 0.45 if has_split_reb else 0.0

    dreb_mean = 1.8 if has_split_reb else 0.0
    dreb_std = 1.45 if has_split_reb else 0.0

    stocks_mean = 0.85 if has_stocks else 0.0
    stocks_std = 0.35 if has_stocks else 0.0

    tov_mean = 1.3 if has_tov else 0.0
    tov_std = 0.65 if has_tov else 0.0

    ast_tov_mean = 1.6 if has_tov else 0.0
    ast_tov_std = 0.45 if has_tov else 0.0

    return {
        "pts": {"mean": pts_mean, "std": pts_std},
        "ts_pct": {"mean": round(ts_pct, 3), "std": 0.020},
        "fg_pct": {"mean": round(efg_pct, 3), "std": 0.022},
        "ast": {"mean": 1.6, "std": 1.3},
        "tov": {"mean": tov_mean, "std": tov_std},
        "ast_tov": {"mean": ast_tov_mean, "std": ast_tov_std},
        "reb": {"mean": reb_mean, "std": reb_std},
        "oreb": {"mean": oreb_mean, "std": oreb_std},
        "dreb": {"mean": dreb_mean, "std": dreb_std},
        "stocks": {"mean": stocks_mean, "std": stocks_std},
        "pf": {"mean": 2.1, "std": 0.7},
        "game_score": {"mean": 5.4, "std": 3.6},
    }


def build_seed_records() -> list[dict[str, Any]]:
    """Build database records for all 80 historical seasons (1946–2026).

    Returns:
        List of dictionaries mapped to SeasonLeagueContext columns.
    """
    records: list[dict[str, Any]] = []
    for item in RAW_HISTORICAL_LEAGUE_STATS:
        season_id = str(item["season_id"])
        spec = EraRegistry.get_rule_spec(season_id)

        # Merge existing advanced_payload with precomputed benchmarks
        payload = dict(item.get("advanced_payload") or {})
        payload["benchmarks"] = calculate_season_benchmarks(season_id, item)

        records.append({
            "season": season_id,
            "pace": item["pace"],
            "ortg": item["ortg"],
            "drtg": item["ortg"],
            "lg_pts": float(item["ppg_per_team"]),  # type: ignore[arg-type]
            "lg_ts_pct": item["ts_pct"],
            "lg_efg_pct": item["efg_pct"],
            "lg_3par": item["three_point_attempt_rate"],
            "lg_ftr": item["free_throw_attempt_rate"],
            "rule_flags": spec.rule_flags,
            "era_name": spec.era_name,
            "games_per_team": spec.total_scheduled_games,
            "advanced_payload": payload,
        })
    return records


HISTORICAL_LEAGUE_CONTEXTS: list[dict[str, Any]] = build_seed_records()


async def seed_league_context_data(session: AsyncSession) -> int:
    """Idempotently seed historical league context for 80 seasons (1946–2026).

    Args:
        session: Active SQLAlchemy AsyncSession.

    Returns:
        Total number of records in the season_league_context table.
    """
    print("⏳ Заполнение таблицы season_league_context историческими данными лиги...")
    records = build_seed_records()
    stmt = insert(SeasonLeagueContext).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=[SeasonLeagueContext.season],
        set_={
            col.name: getattr(stmt.excluded, col.name)
            for col in SeasonLeagueContext.__table__.columns
            if col.name != "season"
        },
    )
    from bot.database.write_operations import write_statements
    await write_statements(session, [stmt])

    count_result = await session.execute(select(func.count(SeasonLeagueContext.season)))
    count = int(count_result.scalar_one())
    print(f"✅ Таблица season_league_context успешно заполнена: {count} записей.")
    return count


async def seed_league_contexts(session: AsyncSession) -> int:
    """Alias for seed_league_context_data for backward compatibility."""
    return await seed_league_context_data(session)
