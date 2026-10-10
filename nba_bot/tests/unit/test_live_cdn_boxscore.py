"""Unit tests for Live CDN Box Score parsing, ISO timing, and fallback pipeline."""
from unittest.mock import AsyncMock, patch
import pytest

from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    TeamBoxScoreDTO,
)
from bot.services.nba_api_adapter import NBAApiAdapter, format_iso_minutes


def test_format_iso_minutes_various_formats():
    """Verify ISO 8601 duration parser handles all NBA Live CDN formats."""
    assert format_iso_minutes("PT24M12.00S") == "24:12"
    assert format_iso_minutes("PT08M05.50S") == "08:05"
    assert format_iso_minutes("PT00M45.00S") == "00:45"
    assert format_iso_minutes("PT30M") == "30:00"
    assert format_iso_minutes("17:25") == "17:25"
    assert format_iso_minutes("DNP") == "DNP"
    assert format_iso_minutes("") == "0:00"
    assert format_iso_minutes(None) == "0:00"


@pytest.mark.asyncio
async def test_live_cdn_boxscore_parsing_and_dto_assembly():
    """Verify adapter successfully parses full CDN Live JSON into GameBoxScoreDTO."""
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    cdn_game_data = {
        "gameId": "0012600009",
        "gameStatus": 2,
        "gameStatusText": "Q3 08:42",
        "gameEt": "2026-10-03T19:00:00-04:00",
        "homeTeam": {
            "teamId": 1610612761,
            "teamName": "Raptors",
            "teamCity": "Toronto",
            "teamTricode": "TOR",
            "score": 78,
            "players": [
                {
                    "personId": 1629628,
                    "name": "RJ Barrett",
                    "jerseyNum": "9",
                    "position": "F",
                    "status": "ACTIVE",
                    "played": "1",
                    "starter": "1",
                    "statistics": {
                        "minutes": "PT17M25.00S",
                        "points": 15,
                        "reboundsTotal": 3,
                        "assists": 1,
                        "steals": 1,
                        "blocks": 0,
                        "fieldGoalsPercentage": 0.333,
                        "plusMinusPoints": 7.0,
                    },
                },
                {
                    "personId": 1630567,
                    "name": "Scottie Barnes",
                    "jerseyNum": "4",
                    "position": "F",
                    "status": "ACTIVE",
                    "played": "1",
                    "starter": "1",
                    "statistics": {
                        "minutes": "PT12M13.00S",
                        "points": 11,
                        "reboundsTotal": 4,
                        "assists": 2,
                        "steals": 0,
                        "blocks": 1,
                        "fieldGoalsPercentage": 0.500,
                        "plusMinusPoints": -2.0,
                    },
                },
                {
                    "personId": 1642867,
                    "name": "Collin Murray-Boyles",
                    "jerseyNum": "21",
                    "position": "",
                    "status": "ACTIVE",
                    "played": "1",
                    "starter": "0",
                    "statistics": {
                        "minutes": "PT20M05.00S",
                        "points": 6,
                        "reboundsTotal": 5,
                        "assists": 1,
                        "steals": 2,
                        "blocks": 1,
                        "fieldGoalsPercentage": 0.600,
                        "plusMinusPoints": 3.0,
                    },
                },
                {
                    "personId": 203937,
                    "name": "Kyle Anderson",
                    "jerseyNum": "1",
                    "position": "",
                    "status": "ACTIVE",
                    "played": "0",
                    "notPlayingReason": "DNP - Coach's Decision",
                    "starter": "0",
                    "statistics": {},
                },
            ],
        },
        "awayTeam": {
            "teamId": 1610612748,
            "teamName": "Heat",
            "teamCity": "Miami",
            "teamTricode": "MIA",
            "score": 85,
            "players": [
                {
                    "personId": 1629639,
                    "name": "Tyler Herro",
                    "jerseyNum": "14",
                    "position": "G",
                    "status": "ACTIVE",
                    "played": "1",
                    "starter": "1",
                    "statistics": {
                        "minutes": "PT22M40.00S",
                        "points": 20,
                        "reboundsTotal": 2,
                        "assists": 4,
                        "steals": 1,
                        "blocks": 0,
                        "fieldGoalsPercentage": 0.550,
                        "plusMinusPoints": 10.0,
                    },
                }
            ],
        },
    }

    parsed = await adapter._parse_cdn_or_v3_boxscore_data(cdn_game_data, "0012600009")
    assert parsed is not None
    assert parsed.game_id == "0012600009"
    assert parsed.status == "live"
    assert parsed.home_team.total_score == 78
    assert parsed.away_team.total_score == 85
    assert parsed.home_team.team_tri == "TOR"
    assert parsed.away_team.team_tri == "MIA"

    # Verify players parsing
    home_players = parsed.home_team.all_players
    assert len(home_players) == 4

    p_barrett = home_players[0]
    assert p_barrett.player_name == "RJ Barrett"
    assert p_barrett.minutes == "17:25"
    assert p_barrett.pts == 15
    assert p_barrett.reb == 3
    assert p_barrett.ast == 1
    assert p_barrett.is_starter is True
    assert p_barrett.is_dnp is False

    p_cmb = next(p for p in home_players if p.player_name == "Collin Murray-Boyles")
    assert p_cmb.minutes == "20:05"
    assert p_cmb.pts == 6
    assert p_cmb.is_starter is False
    assert p_cmb.is_dnp is False

    p_anderson = next(p for p in home_players if p.player_name == "Kyle Anderson")
    assert p_anderson.minutes == "DNP"
    assert p_anderson.pts == 0
    assert p_anderson.is_dnp is True


@pytest.mark.asyncio
async def test_live_cdn_priority_over_traditional():
    """Verify that when CDN returns valid data, traditional endpoint is NOT invoked."""
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    mock_cdn_dto = GameBoxScoreDTO(
        game_id="0012600009",
        game_date="2026-10-03",
        status="live",
        home_team=TeamBoxScoreDTO(
            game_id="0012600009", team_id=1, team_name="Home", team_tri="HOM", is_home=True, total_score=100,
            starters=[BoxScorePlayerItemDTO(player_id=1, player_name="P1", is_starter=True, pts=20)],
        ),
        away_team=TeamBoxScoreDTO(
            game_id="0012600009", team_id=2, team_name="Away", team_tri="AWY", is_home=False, total_score=90,
            starters=[BoxScorePlayerItemDTO(player_id=2, player_name="P2", is_starter=True, pts=15)],
        ),
    )

    with patch.object(adapter, "_fetch_cdn_live_box_score", AsyncMock(return_value=mock_cdn_dto)):
        with patch.object(adapter, "_fetch_traditional_box_score", AsyncMock()) as mock_trad:
            res = await adapter.get_game_box_score("0012600009")
            assert res.model_copy(update={"fetched_at": None}) == mock_cdn_dto
            assert res.fetched_at is not None
            mock_trad.assert_not_called()


@pytest.mark.asyncio
async def test_live_cdn_fallback_to_traditional_when_cdn_fails():
    """Verify fallback to traditional box score when CDN returns None or fails."""
    adapter = NBAApiAdapter(live_source_mode="cdn_primary")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    mock_trad_dto = GameBoxScoreDTO(
        game_id="0012600009",
        game_date="2026-10-03",
        status="final",
        home_team=TeamBoxScoreDTO(
            game_id="0012600009", team_id=1, team_name="Home", team_tri="HOM", is_home=True, total_score=105,
            starters=[BoxScorePlayerItemDTO(player_id=1, player_name="P1", is_starter=True, pts=25)],
        ),
        away_team=TeamBoxScoreDTO(
            game_id="0012600009", team_id=2, team_name="Away", team_tri="AWY", is_home=False, total_score=129,
            starters=[BoxScorePlayerItemDTO(player_id=2, player_name="P2", is_starter=True, pts=30)],
        ),
    )

    with patch.object(adapter, "_fetch_cdn_live_box_score", AsyncMock(return_value=None)):
        with patch.object(adapter, "_fetch_traditional_box_score", AsyncMock(return_value=mock_trad_dto)) as mock_trad:
            res = await adapter.get_game_box_score("0012600009")
            assert res.model_copy(update={"fetched_at": None}) == mock_trad_dto
            assert res.fetched_at is not None
            mock_trad.assert_called_once_with("0012600009")
