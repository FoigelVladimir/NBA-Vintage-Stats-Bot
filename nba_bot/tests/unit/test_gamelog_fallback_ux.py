"""Unit tests for Game Log fallback logic and season display in headers."""
import pytest
from unittest.mock import AsyncMock, Mock, patch

from bot.players.handlers import format_game_log
from bot.schemas.stats import GameLogEntryDTO, PlayerBioDTO
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.fixture
def sample_bio() -> PlayerBioDTO:
    return PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        position="F",
        jersey_number="23",
        team_name="Los Angeles Lakers",
        height="2.06 м (6'9\")",
        weight="113 кг (250 lbs)",
        draft="2003 R1 Pick 1",
        college_or_country="St. Vincent-St. Mary HS (OH)",
        is_active=True,
        photo_url="https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png",
    )


def test_gamelog_entry_dto_has_season_id():
    """Verify GameLogEntryDTO holds season_id attribute."""
    entry = GameLogEntryDTO(
        game_date="Nov 20, 2024",
        matchup="LAL vs. GSW",
        wl="W (+8)",
        min=36,
        pts=28,
        reb=8,
        ast=10,
        season_type="Regular Season",
        game_badge="🏀 РЕГ",
        season_id="2023-24",
    )
    assert entry.season_id == "2023-24"
    assert entry.pts == 28


def test_format_game_log_with_season_id_regular(sample_bio):
    """Verify header displays season in regular season slice badge."""
    entries = [
        GameLogEntryDTO(
            game_date="Nov 20, 2024",
            matchup="LAL vs. GSW",
            wl="W (+8)",
            pts=28,
            season_type="Regular Season",
            season_id="2023-24",
        )
    ]
    rendered = format_game_log(sample_bio, entries, season_type="Regular Season")
    assert "📅 <b>ПОСЛЕДНИЕ МАТЧИ: LeBron James</b>" in rendered
    assert "Срез: <b>🏀 Регулярка 2023-24</b>" in rendered


def test_format_game_log_with_season_id_playoffs(sample_bio):
    """Verify header displays season in playoffs slice badge."""
    entries = [
        GameLogEntryDTO(
            game_date="May 12, 2024",
            matchup="LAL vs. DEN",
            wl="L (-7)",
            pts=26,
            season_type="Playoffs",
            season_id="2023-24",
        )
    ]
    rendered = format_game_log(sample_bio, entries, season_type="Playoffs")
    assert "📅 <b>ПОСЛЕДНИЕ МАТЧИ: LeBron James</b>" in rendered
    assert "Срез: <b>🏆 Плей-офф 2023-24</b>" in rendered


def test_format_game_log_empty_message_when_no_games(sample_bio):
    """Verify appropriate fallback message when games list is completely empty."""
    rendered = format_game_log(sample_bio, [], season_type="Regular Season")
    assert "Матчи не найдены для выбранного типа турнира." in rendered


@pytest.mark.asyncio
async def test_nba_api_adapter_gamelog_fallback_when_current_empty():
    """Verify NBAApiAdapter falls back to player's most recent active season when current games are empty."""
    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.build_key = Mock(return_value="gamelog:2544:regular")
    adapter.cache.get.return_value = None

    # Career stats showing last active season is 2023-24 with GP=71
    career_mock = {
        "resultSets": [
            {
                "name": "SeasonTotalsRegularSeason",
                "headers": ["SEASON_ID", "GP", "PTS"],
                "rowSet": [
                    ["2022-23", 55, 1590],
                    ["2023-24", 71, 1822],
                ]
            }
        ]
    }

    # 2023-24 gamelog return
    fallback_gamelog_mock = {
        "resultSets": [
            {
                "name": "PlayerGameLog",
                "headers": ["GAME_DATE", "MATCHUP", "WL", "MIN", "PTS", "REB", "AST", "STL", "BLK", "FG_PCT"],
                "rowSet": [
                    ["APR 14, 2024", "LAL @ NOP", "W", 38, 28, 11, 17, 5, 1, 0.550],
                ]
            }
        ]
    }

    call_count = 0

    async def mock_execute(fn):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # First call for current season gamelog -> returns empty
            return {"resultSets": [{"name": "PlayerGameLog", "headers": [], "rowSet": []}]}
        elif call_count == 2:
            # Second call for fallback season gamelog -> returns games
            return fallback_gamelog_mock
        return {}

    with patch.object(adapter, "_fetch_career_stats_dict", new=AsyncMock(return_value=career_mock)), \
         patch.object(adapter, "_execute_with_resilience", side_effect=mock_execute):
        entries = await adapter.get_game_log(player_id=2544, season_type="Regular Season")

    assert len(entries) == 1
    assert entries[0].pts == 28
    assert entries[0].season_id == "2023-24"
