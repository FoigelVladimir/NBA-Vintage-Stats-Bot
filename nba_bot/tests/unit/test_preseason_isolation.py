"""Unit tests for preseason isolation, zero data pollution guard, and GameID barriers."""
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalStanding
from bot.database.repositories.standings_repository import StandingsRepository
from bot.services.live_daemon import LiveDaemon
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_preseason_game_does_not_update_standings(test_session: AsyncSession):
    """Verify that completed preseason games (GameID starting with 001) never alter team standings."""
    repo = StandingsRepository(test_session)

    # Initialize 0-0 records for Miami (home) and Toronto (away)
    mia = HistoricalStanding(
        season="2026-27",
        conference="East",
        rank=1,
        team_id=1610612748,
        team_name="Miami Heat",
        abbreviation="MIA",
        wins=0,
        losses=0,
        win_pct=0.0,
    )
    tor = HistoricalStanding(
        season="2026-27",
        conference="East",
        rank=2,
        team_id=1610612761,
        team_name="Toronto Raptors",
        abbreviation="TOR",
        wins=0,
        losses=0,
        win_pct=0.0,
    )
    test_session.add_all([mia, tor])
    await test_session.commit()

    # 1. Attempt updating standings with Preseason game (001...)
    pre_result = await repo.update_standings_from_game(
        game_id="0012600001",
        home_team_id=1610612748,
        home_score=105,
        away_team_id=1610612761,
        away_score=101,
        season="2026-27",
    )
    assert pre_result is False

    # Standings must remain 0-0
    standings = await repo.get_by_season("2026-27")
    mia_entry = next(s for s in standings if s.team_id == 1610612748)
    tor_entry = next(s for s in standings if s.team_id == 1610612761)
    assert mia_entry.wins == 0
    assert mia_entry.losses == 0
    assert tor_entry.wins == 0
    assert tor_entry.losses == 0

    # 2. Update with Regular Season game (002...)
    reg_result = await repo.update_standings_from_game(
        game_id="0022600001",
        home_team_id=1610612748,
        home_score=105,
        away_team_id=1610612761,
        away_score=101,
        season="2026-27",
    )
    assert reg_result is True

    # Standings must now reflect 1-0 for MIA and 0-1 for TOR
    standings_after = await repo.get_by_season("2026-27")
    mia_after = next(s for s in standings_after if s.team_id == 1610612748)
    tor_after = next(s for s in standings_after if s.team_id == 1610612761)
    assert mia_after.wins == 1
    assert mia_after.losses == 0
    assert tor_after.wins == 0
    assert tor_after.losses == 1


@pytest.mark.asyncio
async def test_live_daemon_post_game_sync_skips_preseason_games():
    """Verify that post_game_sync immediately aborts for preseason games and updates 0 players."""
    mock_provider = AsyncMock()
    daemon = LiveDaemon(stats_provider=mock_provider)

    synced = await daemon.post_game_sync("0012600001")
    assert synced == 0
    mock_provider.get_game_box_score.assert_not_called()


@pytest.mark.asyncio
async def test_player_career_stats_strictly_uses_regular_season():
    """Verify that PlayerCareerStats strictly extracts CareerTotalsRegularSeason."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    mock_career_data = {
        "resultSets": [
            {
                "name": "CareerTotalsRegularSeason",
                "headers": ["PLAYER_ID", "GP", "PTS", "REB", "AST", "STL", "BLK", "MIN", "FG_PCT", "FG3_PCT", "FT_PCT"],
                "rowSet": [[201939, 950, 23500.0, 4500.0, 6000.0, 1500.0, 250.0, 32000.0, 0.475, 0.428, 0.910]],
            },
            {
                "name": "CareerTotalsPreSeason",
                "headers": ["PLAYER_ID", "GP", "PTS", "REB", "AST", "STL", "BLK", "MIN", "FG_PCT", "FG3_PCT", "FT_PCT"],
                "rowSet": [[201939, 45, 800.0, 150.0, 200.0, 50.0, 10.0, 1000.0, 0.460, 0.410, 0.900]],
            },
        ]
    }

    with patch.object(adapter, "_fetch_career_stats_dict", return_value=mock_career_data):
        with patch.object(adapter, "_get_local_player_row", return_value=None):
            stats = await adapter.get_career_stats(201939)

    # Preseason games (45) must NOT be added to regular season gp_total (950)
    from bot.database.archive_read_repository import get_player_career_stats
    assert stats == get_player_career_stats(201939)
    assert stats.gp_total == 1069
    assert stats.pts_total == 26528.0


@pytest.mark.asyncio
async def test_gamelog_excludes_preseason_from_regular_season():
    """Verify that get_game_log excludes preseason matches from regular season cut and badges them PRE."""
    adapter = NBAApiAdapter(prefer_local_history=False)
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    mock_rows = [
        # Preseason match
        ["0012600001", "OCT 03, 2026", "MIA vs. TOR", "W", 22, 18, 4, 5, 1, 0, 0.500],
        # Regular season match
        ["0022600001", "OCT 22, 2026", "MIA @ ORL", "W", 34, 28, 6, 7, 2, 1, 0.550],
    ]
    mock_headers = ["GAME_ID", "GAME_DATE", "MATCHUP", "WL", "MIN", "PTS", "REB", "AST", "STL", "BLK", "FG_PCT"]

    mock_gamelog_data = {
        "resultSets": [
            {
                "name": "PlayerGameLog",
                "headers": mock_headers,
                "rowSet": mock_rows,
            }
        ]
    }

    with patch.object(adapter, "_execute_with_resilience", return_value=mock_gamelog_data):
        with patch.object(adapter, "_get_local_player_row", return_value={"is_active": True}):
            # 1. Request Regular Season
            reg_entries = await adapter.get_game_log(player_id=101, limit=5, season_type="Regular Season")
            assert len(reg_entries) == 1
            assert reg_entries[0].game_id == "0022600001"
            assert reg_entries[0].game_badge == "🏀 РЕГ"

            # 2. Request Pre Season
            pre_entries = await adapter.get_game_log(player_id=101, limit=5, season_type="Pre Season")
            assert len(pre_entries) == 1
            assert pre_entries[0].game_id == "0012600001"
            assert pre_entries[0].game_badge == "⚡️ PRE"
