"""Unit tests verifying Iron Live Scoreboard parsing and state machine."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch
import pytest

from bot.presentation.grid_formatter import format_scoreboard_view
from bot.schemas.scoreboard import GameStatus, ScoreboardDTO
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_live_scoreboard_parsing_game_status_1_with_points_is_live():
    """Verify that when GAME_STATUS_ID == 1 but LineScore has points (PTS > 0),

    the adapter state machine resolves GameStatus.LIVE with real scores and clock.
    """
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    raw_data = {
        "resultSets": [
            {
                "name": "GameHeader",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "GAME_STATUS_ID",
                    "GAME_STATUS_TEXT", "GAMECODE", "HOME_TEAM_ID", "VISITOR_TEAM_ID",
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "NATL_TV_BROADCASTER_ABBREVIATION",
                    "HOME_TV_BROADCASTER_ABBREVIATION", "AWAY_TV_BROADCASTER_ABBREVIATION",
                    "LIVE_PERIOD_TIME_BCAST", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1, "Q2 04:12", "20261004/TORMIA",
                        1610612748, 1610612761, "2026", 2, "04:12", None, None, None,
                        None, "Kaseya Center", 1,
                    ],
                    [
                        "2026-10-04", 2, "0012600002", 3, "Final", "20261004/BOSNYK",
                        1610612738, 1610612752, "2026", 4, "", None, None, None,
                        None, "TD Garden", 1,
                    ],
                    [
                        "2026-10-04", 3, "0012600003", 1, "10:30 pm ET", "20261004/LALGSW",
                        1610612744, 1610612747, "2026", 0, "", None, None, None,
                        None, "Chase Center", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                    "FG_PCT", "FT_PCT", "FG3_PCT", "AST", "REB", "TOV",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1610612748, "MIA", "Miami", "Heat",
                        "0-0", 26, 22, 0, 0, 0, 48, 0.48, 0.80, 0.35, 12, 20, 5,
                    ],
                    [
                        "2026-10-04", 1, "0012600001", 1610612761, "TOR", "Toronto", "Raptors",
                        "0-0", 24, 18, 0, 0, 0, 42, 0.45, 0.75, 0.30, 10, 18, 6,
                    ],
                    [
                        "2026-10-04", 2, "0012600002", 1610612738, "BOS", "Boston", "Celtics",
                        "0-0", 30, 25, 28, 27, 0, 110, 0.49, 0.82, 0.38, 25, 45, 11,
                    ],
                    [
                        "2026-10-04", 2, "0012600002", 1610612752, "NYK", "New York", "Knicks",
                        "0-0", 25, 22, 26, 28, 0, 101, 0.44, 0.78, 0.32, 21, 40, 14,
                    ],
                    [
                        "2026-10-04", 3, "0012600003", 1610612744, "GSW", "Golden State", "Warriors",
                        "0-0", None, None, None, None, 0, None, None, None, None, None, None, None,
                    ],
                    [
                        "2026-10-04", 3, "0012600003", 1610612747, "LAL", "Los Angeles", "Lakers",
                        "0-0", None, None, None, None, 0, None, None, None, None, None, None, None,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "HOME_TEAM_ID", "VISITOR_TEAM_ID", "GAME_DATE_EST", "HOME_TEAM_WINS", "HOME_TEAM_LOSSES", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", AsyncMock(return_value=raw_data)):
        scoreboard = await adapter.get_scoreboard("2026-10-04")

    assert len(scoreboard.games) == 3

    # Match 1: Live preseason match with GAME_STATUS_ID == 1
    g1 = scoreboard.games[0]
    assert g1.status == GameStatus.LIVE
    assert g1.home_score == 48
    assert g1.away_score == 42
    assert g1.home_team_tri == "MIA"
    assert g1.away_team_tri == "TOR"
    assert g1.game_clock == "Q2 04:12"

    # Match 2: Final
    g2 = scoreboard.games[1]
    assert g2.status == GameStatus.FINAL
    assert g2.home_score == 110
    assert g2.away_score == 101

    # Match 3: Scheduled future game
    g3 = scoreboard.games[2]
    assert g3.status == GameStatus.SCHEDULED
    assert g3.home_score is None
    assert g3.away_score is None

    # Check grid representation
    grid = format_scoreboard_view(scoreboard)
    assert "🟢 LIVE │ Q2 04:12" in grid
    assert "TOR   42  │  MIA   48" in grid
    assert "🏁 FINAL" in grid
    assert "NYK  101  │  BOS  110" in grid
    assert "LAL    —  │  GSW    —" in grid


@pytest.mark.asyncio
async def test_live_scoreboard_start_time_passed_triggers_live_status():
    """Verify that when start_time_utc has passed, status resolves to LIVE even if PTS is initially 0."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    past_time_text = "1:00 am ET"  # Will parse to an earlier UTC time today
    raw_data = {
        "resultSets": [
            {
                "name": "GameHeader",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "GAME_STATUS_ID",
                    "GAME_STATUS_TEXT", "GAMECODE", "HOME_TEAM_ID", "VISITOR_TEAM_ID",
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "NATL_TV_BROADCASTER_ABBREVIATION",
                    "HOME_TV_BROADCASTER_ABBREVIATION", "AWAY_TV_BROADCASTER_ABBREVIATION",
                    "LIVE_PERIOD_TIME_BCAST", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600010", 1, past_time_text, "20261004/CHIMIL",
                        1610612749, 1610612741, "2026", 1, "11:50", None, None, None,
                        None, "Fiserv Forum", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                    "FG_PCT", "FT_PCT", "FG3_PCT", "AST", "REB", "TOV",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600010", 1610612749, "MIL", "Milwaukee", "Bucks",
                        "0-0", 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0,
                    ],
                    [
                        "2026-10-04", 1, "0012600010", 1610612741, "CHI", "Chicago", "Bulls",
                        "0-0", 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "HOME_TEAM_ID", "VISITOR_TEAM_ID", "GAME_DATE_EST", "HOME_TEAM_WINS", "HOME_TEAM_LOSSES", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", AsyncMock(return_value=raw_data)):
        scoreboard = await adapter.get_scoreboard("2026-10-04")

    g = scoreboard.games[0]
    assert g.status == GameStatus.LIVE
    assert g.home_score == 0
    assert g.away_score == 0
    assert g.home_team_tri == "MIL"
    assert g.away_team_tri == "CHI"
    assert "Q1" in str(g.game_clock)
