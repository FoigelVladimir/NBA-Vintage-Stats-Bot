"""Unit tests for historical standings, franchise lineage normalization, and caching."""
import pytest
from unittest.mock import AsyncMock, patch

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry
from bot.presentation.grid_formatter import format_standings_grid
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
from bot.services.nba_api_adapter import NBAApiAdapter
from tests.conftest import MockStatsProvider


def test_standings_dto_structure_and_immutability():
    """Verify LeagueStandingsDTO and TeamStandingEntryDTO are immutable and conform to schema."""
    entry = TeamStandingEntryDTO(
        team_id=1610612741,
        team_name="Chicago Bulls",
        abbreviation="CHI",
        conference="East",
        rank=1,
        wins=72,
        losses=10,
        win_pct=0.878,
        games_back="-",
        streak="W5",
        l10="8-2",
    )
    standings = LeagueStandingsDTO(east=[entry], west=[], season="1995-96")

    assert standings.season == "1995-96"
    assert len(standings.east) == 1
    assert standings.east[0].team_name == "Chicago Bulls"
    assert standings.east[0].abbreviation == "CHI"
    assert standings.east[0].wins == 72

    with pytest.raises(Exception):
        standings.season = "1996-97"


def test_franchise_lineage_normalization_sonics_1996():
    """Verify OKC franchise ID resolves to Seattle SuperSonics and tri-code SEA in 1995-96."""
    okc_id = 1610612760
    ident = FranchiseLineageRegistry.get_team_identity(okc_id, "1995-96")
    assert ident.team_name == "Seattle SuperSonics"
    assert ident.abbreviation == "SEA"
    assert ident.city == "Seattle"


def test_franchise_lineage_normalization_bullets_1996():
    """Verify Washington franchise ID resolves to Washington Bullets and WSB in 1995-96."""
    was_id = 1610612764
    ident = FranchiseLineageRegistry.get_team_identity(was_id, "1995-96")
    assert ident.team_name == "Washington Bullets"
    assert ident.abbreviation == "WSB"
    assert ident.city == "Washington"


def test_franchise_lineage_normalization_nets_2002():
    """Verify Brooklyn franchise ID resolves to New Jersey Nets and NJN in 2001-02."""
    bkn_id = 1610612751
    ident = FranchiseLineageRegistry.get_team_identity(bkn_id, "2001-02")
    assert ident.team_name == "New Jersey Nets"
    assert ident.abbreviation == "NJN"
    assert ident.city == "New Jersey"


def test_franchise_lineage_modern_era_identity():
    """Verify modern era maintains current team identities."""
    okc_id = 1610612760
    ident = FranchiseLineageRegistry.get_team_identity(okc_id, "2024-25")
    assert ident.team_name == "Oklahoma City Thunder"
    assert ident.abbreviation == "OKC"


@pytest.mark.asyncio
async def test_nba_api_adapter_standings_historical_cache_key_permanent():
    """Verify historical standings (e.g. 1997-98) use key stats:standings:{season} with ttl=None."""
    adapter = NBAApiAdapter(prefer_local=False)
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None
    adapter.cache.set = AsyncMock()

    mock_rs = {
        "name": "Standings",
        "headers": ["TeamID", "Conference", "SeasonID", "PlayoffRank", "WINS", "LOSSES", "WinPCT", "ConferenceGamesBack", "strCurrentStreak", "L10"],
        "rowSet": [
            [1610612741, "East", "21997", 1, 62, 20, 0.756, "-", "W3", "7-3"],
            [1610612762, "West", "21997", 1, 62, 20, 0.756, "-", "W5", "8-2"],
        ]
    }

    adapter._execute_with_resilience = AsyncMock(return_value={"resultSets": [mock_rs]})
    res = await adapter.get_standings(season="1997-98")

    assert res.season == "1997-98"
    assert len(res.east) == 1
    assert len(res.west) == 1
    adapter.cache.set.assert_called_once()
    call_args = adapter.cache.set.call_args
    assert call_args[0][0] == "stats:standings:1997-98"
    assert call_args.kwargs.get("ttl") is None


@pytest.mark.asyncio
async def test_mock_provider_returns_historical_standings():
    """Verify MockStatsProvider supports season parameter and returns era-correct teams."""
    mock_provider = MockStatsProvider()
    standings = await mock_provider.get_standings("1995-96")
    assert standings.season == "1995-96"
    assert standings.east[0].abbreviation == "CHI"
    assert standings.east[0].wins == 72
    assert standings.west[0].abbreviation == "SEA"
    assert standings.west[0].team_name == "Seattle SuperSonics"
    assert standings.west[0].wins == 64


def test_standings_grid_formatting_under_30_chars():
    """Verify format_standings_grid renders lines <= 30 chars for historical teams."""
    teams = [
        TeamStandingEntryDTO(team_id=1610612741, team_name="Chicago Bulls", abbreviation="CHI", conference="East", rank=1, wins=72, losses=10, win_pct=0.878, games_back="-", streak="W5", l10="8-2"),
        TeamStandingEntryDTO(team_id=1610612760, team_name="Seattle SuperSonics", abbreviation="SEA", conference="West", rank=1, wins=64, losses=18, win_pct=0.780, games_back="-", streak="W4", l10="8-2"),
    ]
    grid = format_standings_grid(teams)
    for line in grid.splitlines():
        assert len(line) <= 30, f"Line '{line}' exceeds 30 chars (len={len(line)})"
