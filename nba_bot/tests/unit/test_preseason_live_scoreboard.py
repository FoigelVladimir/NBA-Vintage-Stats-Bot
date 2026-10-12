"""Unit tests for live preseason scoreboard parsing and forced live box score opening."""
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from bot.handlers.scoreboard import callback_scoreboard_box_score, set_scoreboard_stats_provider
from bot.keyboards.scoreboard import BoxScoreNavCallback
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
    TeamBoxScoreDTO,
)
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_preseason_live_scoreboard_parsing():
    """Emulate raw ScoreboardV2 response with preseason game (0012600001, Q2 04:12, MIA 48 - TOR 42).

    Verify GameStatus.LIVE is set instead of SCHEDULED, and clock translates real quarter.
    """
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    raw_scoreboard_data = {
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
                    ]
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
                ],
            },
            {
                "name": "SeriesStandings",
                "headers": ["GAME_ID", "HOME_TEAM_ID", "VISITOR_TEAM_ID", "GAME_DATE_EST", "HOME_TEAM_WINS", "HOME_TEAM_LOSSES", "SERIES_LEADER"],
                "rowSet": [],
            },
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", AsyncMock(return_value=raw_scoreboard_data)):
        scoreboard = await adapter.get_scoreboard(game_date="2026-10-04")

    assert len(scoreboard.games) == 1
    game = scoreboard.games[0]
    assert game.game_id == "0012600001"
    assert game.status == GameStatus.LIVE
    assert game.home_score == 48
    assert game.away_score == 42
    assert "Q2" in str(game.game_clock)
    assert "04:12" in str(game.game_clock)


@pytest.mark.asyncio
async def test_preseason_live_box_score_opened_without_scheduled_alert():
    """Verify that when a match is LIVE or has live points, callback_scoreboard_box_score opens the Box Score without scheduled alert."""
    mock_provider = AsyncMock()

    player1 = BoxScorePlayerItemDTO(
        player_id=1629130,
        player_name="Tyler Herro",
        position="G",
        minutes="16:24",
        pts=14,
        reb=3,
        ast=4,
        stl=1,
        blk=0,
        fg_pct=0.50,
        plus_minus=6,
        is_starter=True,
    )
    home_team_box = TeamBoxScoreDTO(
        game_id="0012600001",
        team_id=1610612748,
        team_name="Miami Heat",
        team_tri="MIA",
        is_home=True,
        total_score=48,
        starters=[player1],
        bench=[],
        all_players=[player1],
    )
    away_team_box = TeamBoxScoreDTO(
        game_id="0012600001",
        team_id=1610612761,
        team_name="Toronto Raptors",
        team_tri="TOR",
        is_home=False,
        total_score=42,
        starters=[],
        bench=[],
        all_players=[],
    )

    box_score_dto = GameBoxScoreDTO(
        game_id="0012600001",
        game_date="2026-10-04",
        status="live",
        home_team=home_team_box,
        away_team=away_team_box,
    )
    mock_provider.get_game_box_score.return_value = box_score_dto
    mock_provider.get_game_date.return_value = box_score_dto.game_date

    mock_scoreboard = ScoreboardDTO(
        date_str="2026-10-04",
        games=[
            GameScoreEntryDTO(
                game_id="0012600001",
                home_team_id=1610612748,
                home_team_name="Miami Heat",
                home_team_tri="MIA",
                home_score=48,
                away_team_id=1610612761,
                away_team_name="Toronto Raptors",
                away_team_tri="TOR",
                away_score=42,
                status=GameStatus.LIVE,
                game_clock="Q2 04:12",
            )
        ],
        total_games=1,
    )
    mock_provider.get_scoreboard.return_value = mock_scoreboard

    set_scoreboard_stats_provider(mock_provider)

    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()

    callback_data = BoxScoreNavCallback(game_id="0012600001", team_side="home", page=1)

    await callback_scoreboard_box_score(callback, callback_data)

    # Verify that scheduled alert was NOT shown
    for call_args in callback.answer.call_args_list:
        kwargs = call_args[1] if len(call_args) > 1 else {}
        args = call_args[0] if len(call_args) > 0 else ()
        if kwargs.get("show_alert"):
            assert "будет доступен после начала игры" not in str(args)

    # Verify that message text was edited to display box score
    callback.message.edit_text.assert_called_once()
    edited_text = callback.message.edit_text.call_args[1]["text"]
    assert "MIA" in edited_text or "Heat" in edited_text or "Tyler Herro" in edited_text
