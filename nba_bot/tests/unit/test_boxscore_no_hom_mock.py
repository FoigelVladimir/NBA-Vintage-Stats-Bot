"""Unit tests verifying eradication of HOM/AWY mocks and reliable Box Score fallback routing."""
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from bot.handlers.scoreboard import (
    callback_scoreboard_box_score,
    set_scoreboard_stats_provider,
)
from bot.keyboards.scoreboard import BoxScoreNavCallback
from bot.presentation.grid_formatter import format_box_score_page
from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
    TeamBoxScoreDTO,
)
from bot.schemas.team import RosterPlayerDTO, TeamRosterDTO
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_boxscore_adapter_resolves_real_teams_and_roster_when_empty_player_stats():
    """Verify that when BoxScoreTraditionalV2 returns empty PlayerStats,

    adapter resolves authentic team identities and loads team roster with DNP marks,
    avoiding HOM/AWY tricode mocks and 'Состав пуст'.
    """
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    # Empty PlayerStats and minimal TeamStats for MIA (1610612748) vs TOR (1610612761)
    raw_box_data = {
        "resultSets": [
            {
                "name": "PlayerStats",
                "headers": [
                    "GAME_ID", "TEAM_ID", "TEAM_ABBREVIATION", "TEAM_CITY",
                    "PLAYER_ID", "PLAYER_NAME", "START_POSITION", "COMMENT",
                    "MIN", "PTS", "REB", "AST", "STL", "BLK", "FG_PCT", "PLUS_MINUS"
                ],
                "rowSet": [],  # Empty player stats!
            },
            {
                "name": "TeamStats",
                "headers": ["GAME_ID", "TEAM_ID", "TEAM_NAME", "TEAM_ABBREVIATION", "TEAM_CITY", "PTS"],
                "rowSet": [
                    ["0012600001", 1610612761, "Raptors", "TOR", "Toronto", 42],
                    ["0012600001", 1610612748, "Heat", "MIA", "Miami", 48],
                ],
            },
        ]
    }

    mock_mia_roster = TeamRosterDTO(
        team_id=1610612748,
        team_name="Miami Heat",
        team_abbreviation="MIA",
        season="2025-26",
        players=[
            RosterPlayerDTO(player_id=1629130, full_name="Tyler Herro", jersey_number="14", position="G"),
            RosterPlayerDTO(player_id=1628389, full_name="Bam Adebayo", jersey_number="13", position="C"),
            RosterPlayerDTO(player_id=202710, full_name="Jimmy Butler", jersey_number="22", position="F"),
            RosterPlayerDTO(player_id=1631107, full_name="Nikola Jovic", jersey_number="5", position="F"),
            RosterPlayerDTO(player_id=1631115, full_name="Jaime Jaquez Jr.", jersey_number="11", position="G"),
        ],
    )

    mock_tor_roster = TeamRosterDTO(
        team_id=1610612761,
        team_name="Toronto Raptors",
        team_abbreviation="TOR",
        season="2025-26",
        players=[
            RosterPlayerDTO(player_id=1630567, full_name="Scottie Barnes", jersey_number="4", position="F"),
            RosterPlayerDTO(player_id=1630167, full_name="RJ Barrett", jersey_number="9", position="F"),
        ],
    )

    async def mock_get_team_roster(team_id: int, season=None):
        if team_id == 1610612748:
            return mock_mia_roster
        return mock_tor_roster

    with patch.object(adapter, "_execute_with_resilience", AsyncMock(return_value=raw_box_data)):
        with patch.object(adapter, "get_team_roster", side_effect=mock_get_team_roster):
            box_score = await adapter.get_game_box_score("0012600001")

    # Verify team metadata has zero HOM/AWY or Home Team mocks
    assert box_score.home_team.team_tri == "MIA"
    assert box_score.away_team.team_tri == "TOR"
    assert "Heat" in box_score.home_team.team_name
    assert "Raptors" in box_score.away_team.team_name
    assert box_score.home_team.total_score == 48
    assert box_score.away_team.total_score == 42

    # Verify roster players were loaded and marked as DNP
    assert len(box_score.home_team.all_players) == 5
    assert box_score.home_team.all_players[0].player_name == "Tyler Herro"
    assert box_score.home_team.all_players[0].is_dnp is True
    assert box_score.home_team.all_players[0].minutes == "DNP"
    assert box_score.home_team.all_players[0].pts == 0

    assert len(box_score.away_team.all_players) == 2
    assert box_score.away_team.all_players[0].player_name == "Scottie Barnes"

    # Verify rendered view does NOT say "Состав пуст" or "(HOM) — 0"
    view_text = format_box_score_page(box_score.home_team, page=1, per_page=5, width=28)
    assert "Состав пуст" not in view_text
    assert "HOM" not in view_text
    assert "AWY" not in view_text
    assert "MIA" in view_text
    assert "T.Herro" in view_text
    assert "DNP" in view_text


@pytest.mark.asyncio
async def test_callback_scoreboard_box_score_direct_routing_no_scoreboard_dependency():
    """Verify that callback_scoreboard_box_score routes directly to get_game_box_score

    without performing a blocking search in today's scoreboard.
    """
    mock_provider = AsyncMock()

    player = BoxScorePlayerItemDTO(
        player_id=1629130,
        player_name="Tyler Herro",
        position="G",
        minutes="18:00",
        pts=16,
        reb=4,
        ast=5,
        stl=1,
        blk=0,
        is_starter=True,
    )
    home_box = TeamBoxScoreDTO(
        game_id="0012600001",
        team_id=1610612748,
        team_name="Miami Heat",
        team_tri="MIA",
        is_home=True,
        total_score=48,
        starters=[player],
        bench=[],
        all_players=[player],
    )
    away_box = TeamBoxScoreDTO(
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
    box_dto = GameBoxScoreDTO(
        game_id="0012600001",
        game_date="2026-10-04",
        status="live",
        home_team=home_box,
        away_team=away_box,
    )

    mock_provider.get_game_box_score.return_value = box_dto
    set_scoreboard_stats_provider(mock_provider)

    callback = AsyncMock()
    callback.message = AsyncMock()
    callback.message.photo = False
    callback_data = BoxScoreNavCallback(game_id="0012600001", team_side="home", page=1)

    await callback_scoreboard_box_score(callback, callback_data)

    # Must invoke get_game_box_score directly with the passed game_id
    mock_provider.get_game_box_score.assert_called_once_with("0012600001")
    assert callback.message.edit_text.called
    edited_text = callback.message.edit_text.call_args[1]["text"]
    assert "MIA" in edited_text
    assert "T.Herro" in edited_text
    assert "HOM" not in edited_text
