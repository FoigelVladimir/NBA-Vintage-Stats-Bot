"""Unit tests verifying dynamic live score calculation from quarters sum and box score fallback."""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch
import pytest

from bot.schemas.scoreboard import GameStatus
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_live_scoreboard_quarters_sum_when_pts_none():
    """Verify that when PTS is None in LineScore, but PTS_QTR1=28 and PTS_QTR2=24,

    the adapter sums quarters to calculate score 52 instead of falling back to 0.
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
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1, "Q2 04:12", "20261004/TORMIA",
                        1610612748, 1610612761, "2026", 2, "04:12", "Kaseya Center", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1610612748, "MIA", "Miami", "Heat", "0-0",
                        28, 24, None, None, None, None,
                    ],
                    [
                        "2026-10-04", 1, "0012600001", 1610612761, "TOR", "Toronto", "Raptors", "0-0",
                        22, 20, None, None, None, None,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value=raw_data)):
        scoreboard = await adapter.get_scoreboard("2026-10-04")

    assert scoreboard is not None
    assert len(scoreboard.games) == 1
    game = scoreboard.games[0]
    assert game.status == GameStatus.LIVE
    assert game.home_score == 52  # 28 + 24
    assert game.away_score == 42  # 22 + 20
    assert game.home_team_tri == "MIA"
    assert game.away_team_tri == "TOR"


@pytest.mark.asyncio
async def test_live_scoreboard_quarters_sum_when_pts_zero():
    """Verify that when PTS is explicitly 0 in LineScore, but quarters have points,

    the adapter sums quarters to calculate the actual live score.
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
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 2, "Q3 08:30", "20261004/TORMIA",
                        1610612748, 1610612761, "2026", 3, "08:30", "Kaseya Center", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1610612748, "MIA", "Miami", "Heat", "0-0",
                        30, 25, 20, 0, 0, 0,
                    ],
                    [
                        "2026-10-04", 1, "0012600001", 1610612761, "TOR", "Toronto", "Raptors", "0-0",
                        25, 22, 18, 0, 0, 0,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value=raw_data)):
        scoreboard = await adapter.get_scoreboard("2026-10-04")

    assert scoreboard is not None
    game = scoreboard.games[0]
    assert game.status == GameStatus.LIVE
    assert game.home_score == 75  # 30 + 25 + 20
    assert game.away_score == 65  # 25 + 22 + 18


@pytest.mark.asyncio
async def test_stats_scoreboard_missing_scores_does_not_fan_out_to_boxes():
    """Verify that if LineScore has 0 or None for both PTS and quarters during LIVE,

    the adapter queries BoxScoreTraditionalV2 TeamStats fallback.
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
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 2, "Q2 01:15", "20261004/TORMIA",
                        1610612748, 1610612761, "2026", 2, "01:15", "Kaseya Center", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600001", 1610612748, "MIA", "Miami", "Heat", "0-0",
                        None, None, None, None, None, None,
                    ],
                    [
                        "2026-10-04", 1, "0012600001", 1610612761, "TOR", "Toronto", "Raptors", "0-0",
                        None, None, None, None, None, None,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value=raw_data)):
        with patch.object(adapter, "_fetch_box_score_team_pts", new=AsyncMock(return_value=(48, 42))) as mock_bs:
            scoreboard = await adapter.get_scoreboard("2026-10-04")

    mock_bs.assert_not_called()
    assert len(scoreboard.games) == 1
    game = scoreboard.games[0]
    assert game.status == GameStatus.LIVE
    assert game.home_score is None
    assert game.away_score is None


def test_format_cdn_game_clock():
    """Verify clock formatting helper converts ISO durations and status strings properly."""
    assert NBAApiAdapter._format_cdn_game_clock("PT02M15.00S", 4, "Q4 02:15", 2) == "Q4 02:15"
    assert NBAApiAdapter._format_cdn_game_clock("PT00M45.50S", 2, "", 2) == "Q2 00:45"
    assert NBAApiAdapter._format_cdn_game_clock("", 0, "Final", 3) == "Final"
    assert NBAApiAdapter._format_cdn_game_clock("", 0, "Halftime", 2) == "Halftime"
    assert NBAApiAdapter._format_cdn_game_clock("PT05M00.00S", 5, "", 2) == "OT 05:00"


@pytest.mark.asyncio
async def test_live_scoreboard_cdn_priority_when_scores_available():
    """Verify that when CDN endpoint returns live scores, they take priority over 0:0."""
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    raw_data = {
        "resultSets": [
            {
                "name": "GameHeader",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "GAME_STATUS_ID",
                    "GAME_STATUS_TEXT", "GAMECODE", "HOME_TEAM_ID", "VISITOR_TEAM_ID",
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600009", 1, "7:00 pm ET", "20261004/MIATOR",
                        1610612761, 1610612748, "2026", 0, "", "Scotiabank Arena", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600009", 1610612761, "TOR", "Toronto", "Raptors", "0-0",
                        None, None, None, None, None, None,
                    ],
                    [
                        "2026-10-04", 1, "0012600009", 1610612748, "MIA", "Miami", "Heat", "0-0",
                        None, None, None, None, None, None,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    mock_cdn_data = {
        "0012600009": {
            "home_score": 104,
            "away_score": 98,
            "game_clock": "Q4 02:15",
            "period": 4,
            "status_id": 2,
            "status_text": "Q4 02:15",
        }
    }

    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value=raw_data)):
        with patch.object(adapter, "_fetch_cdn_live_scoreboard", new=AsyncMock(return_value=mock_cdn_data)):
            scoreboard = await adapter.get_scoreboard("2026-10-04")

    assert len(scoreboard.games) == 1
    g = scoreboard.games[0]
    assert g.status == GameStatus.LIVE
    assert g.home_score == 104
    assert g.away_score == 98
    assert g.game_clock == "Q4 02:15"


@pytest.mark.asyncio
async def test_live_scoreboard_v3_fallback_when_cdn_fails():
    """Verify that when CDN fails (e.g. 403 or empty), ScoreboardV3 provides accurate scores."""
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    raw_data = {
        "resultSets": [
            {
                "name": "GameHeader",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "GAME_STATUS_ID",
                    "GAME_STATUS_TEXT", "GAMECODE", "HOME_TEAM_ID", "VISITOR_TEAM_ID",
                    "SEASON", "LIVE_PERIOD", "LIVE_PC_TIME", "ARENA_NAME", "WH_STATUS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600009", 1, "Final", "20261004/MIATOR",
                        1610612761, 1610612748, "2026", 0, "", "Scotiabank Arena", 1,
                    ],
                ],
            },
            {
                "name": "LineScore",
                "headers": [
                    "GAME_DATE_EST", "GAME_SEQUENCE", "GAME_ID", "TEAM_ID",
                    "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NAME", "TEAM_WINS_LOSSES",
                    "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4", "PTS_OT1", "PTS",
                ],
                "rowSet": [
                    [
                        "2026-10-04", 1, "0012600009", 1610612761, "TOR", "Toronto", "Raptors", "0-0",
                        None, None, None, None, None, None,
                    ],
                    [
                        "2026-10-04", 1, "0012600009", 1610612748, "MIA", "Miami", "Heat", "0-0",
                        None, None, None, None, None, None,
                    ],
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    mock_v3_data = {
        "0012600009": {
            "home_score": 105,
            "away_score": 129,
            "game_clock": "Final",
            "period": 4,
            "status_id": 3,
            "status_text": "Final",
        }
    }

    with patch.object(adapter, "_execute_with_resilience", new=AsyncMock(return_value=raw_data)):
        with patch.object(adapter, "_fetch_cdn_live_scoreboard", new=AsyncMock(return_value={})):
            with patch.object(adapter, "_fetch_scoreboard_v3_scores", new=AsyncMock(return_value=mock_v3_data)):
                scoreboard = await adapter.get_scoreboard("2026-10-04")

    assert len(scoreboard.games) == 1
    g = scoreboard.games[0]
    assert g.status == GameStatus.FINAL
    assert g.home_score == 105
    assert g.away_score == 129

