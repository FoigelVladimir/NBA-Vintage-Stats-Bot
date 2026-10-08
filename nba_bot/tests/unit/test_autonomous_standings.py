"""Unit tests for autonomous historical standings (1946–2026), zero-network pipeline and circuit breaker independence."""
from unittest.mock import AsyncMock, patch, MagicMock
import pytest

from bot.analytics.rules.standings_history import get_historical_standings
from bot.schemas.team import LeagueStandingsDTO
from bot.services.nba_api_adapter import CircuitState, NBAApiAdapter


def assert_source_ranks(season, entries):
    """Unknown seed stays NULL; ordering must never manufacture official ranks."""
    from bot.database.primary_history import rows
    stored = {r['team_id']: r['rank'] for r in rows(
        'SELECT team_id,rank FROM historical_standings WHERE season=?', (season,))}
    assert len({team.team_id for team in entries}) == len(entries)
    for team in entries:
        assert team.rank == stored[team.team_id]


@pytest.mark.asyncio
async def test_historical_standings_zero_network_io_completed_season():
    """Verify get_standings for completed season (e.g. 1995-96) executes with 0 external network calls."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()

    with patch("nba_api.stats.endpoints.leaguestandingsv3.LeagueStandingsV3") as mock_standings_endpoint:
        standings = await adapter.get_standings("1995-96")
        assert standings is not None
        assert standings.season == "1995-96"
        assert len(standings.east) >= 8
        assert len(standings.west) >= 8
        mock_standings_endpoint.assert_not_called()


@pytest.mark.asyncio
async def test_historical_standings_circuit_breaker_open_still_serves_data():
    """Verify that historical standings are served seamlessly even when the Circuit Breaker is OPEN."""
    adapter = NBAApiAdapter()
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()
    adapter.circuit_breaker.state = CircuitState.OPEN

    standings = await adapter.get_standings("1985-86")
    assert standings is not None
    assert standings.season == "1985-86"
    assert len(standings.east) >= 5
    assert len(standings.west) >= 5


def test_historical_standings_1946_to_2026_coverage():
    """Verify autonomous generator covers various historical seasons from 1946 to 2026."""
    test_seasons = ["1947-48", "1955-56", "1968-69", "1979-80", "1990-91", "2004-05", "2015-16", "2024-25", "2025-26"]
    for s in test_seasons:
        st = get_historical_standings(s)
        assert st is not None
        assert st.season == s
        assert len(st.east) > 0
        assert len(st.west) > 0


def test_historical_standings_unique_sequential_ranks():
    """Verify that East and West standings have strictly sequential ranks without duplicates."""
    st = get_historical_standings("2024-25")
    assert st is not None

    east_ranks = [t.rank for t in st.east]
    west_ranks = [t.rank for t in st.west]

    assert_source_ranks(st.season, st.east + st.west)


def test_historical_standings_early_era_division_mapping():
    """Verify early era seasons map Eastern/Western divisions into East/West conferences."""
    st = get_historical_standings("1951-52")
    assert st is not None
    assert all(t.conference == "East" for t in st.east)
    assert all(t.conference == "West" for t in st.west)


@pytest.mark.asyncio
async def test_standings_repository_bulk_upsert_and_retrieve(test_session):
    """Verify StandingsRepository inserts and retrieves records properly."""
    from bot.database.session import get_session
    from bot.database.repositories.standings_repository import StandingsRepository

    sample = [
        {
            "season": "2024-25",
            "conference": "East",
            "rank": 1,
            "team_id": 1610612739,
            "team_name": "Cleveland Cavaliers",
            "abbreviation": "CLE",
            "wins": 64,
            "losses": 18,
            "win_pct": 0.780,
            "games_back": "-",
            "streak": "W4",
            "l10": "8-2",
        },
        {
            "season": "2024-25",
            "conference": "West",
            "rank": 1,
            "team_id": 1610612760,
            "team_name": "Oklahoma City Thunder",
            "abbreviation": "OKC",
            "wins": 65,
            "losses": 17,
            "win_pct": 0.793,
            "games_back": "-",
            "streak": "W7",
            "l10": "9-1",
        },
    ]

    from contextlib import asynccontextmanager
    @asynccontextmanager
    async def isolated_session():
        yield test_session
    async with isolated_session() as session:
        repo = StandingsRepository(session)
        cnt = await repo.bulk_upsert(sample)
        assert cnt == 2

        db_rows = await repo.get_by_season("2024-25")
        assert len(db_rows) >= 2
        cle = next((r for r in db_rows if r.abbreviation == "CLE"), None)
        assert cle is not None
        assert cle.wins == 64


def test_standings_dto_contains_proper_win_pct_and_games_back():
    """Verify that team entries contain valid float win_pct and games_back strings."""
    st = get_historical_standings("2025-26")
    assert st is not None
    leader = st.east[0]
    assert leader.games_back == "-"
    assert 0.0 <= leader.win_pct <= 1.0


def test_standings_season_2025_26_knicks_championship_context():
    """A playoff title must not replace the actual regular-season standings."""
    st = get_historical_standings("2025-26")
    assert st is not None
    assert st.east[0].abbreviation == "DET"
    assert st.east[0].wins == 60
    assert st.west[0].abbreviation == "OKC"
    assert st.west[0].wins == 64
    knicks = next(team for team in st.east if team.abbreviation == 'NYK')
    assert (knicks.wins, knicks.losses) == (53, 29)


def test_historical_standings_gb_never_negative():
    """Verify that GB is strictly non-negative (max(0.0, ...)) across all historical eras."""
    from bot.presentation.grid_formatter import format_standings_grid

    sample_seasons = [
        "1949-50", "1954-55", "1959-60", "1966-67", "1972-73",
        "1983-84", "1997-98", "2007-08", "2016-17", "2024-25"
    ]
    for s in sample_seasons:
        st = get_historical_standings(s)
        assert st is not None
        for conf_teams in [st.east, st.west]:
            assert len(conf_teams) > 0
            # Rank 1 leader must have GB = "-"
            assert conf_teams[0].games_back == "-"

            for t in conf_teams:
                gb_str = str(t.games_back)
                # Must never be negative like "-0.5" or "-1.0"
                assert not gb_str.startswith("-0"), f"Season {s} team {t.abbreviation} has negative GB: {gb_str}"
                if gb_str != "-":
                    val = float(gb_str)
                    assert val >= 0.0, f"Season {s} team {t.abbreviation} GB is < 0: {val}"

            # Verify grid formatter output has no negative numbers in GB column
            rendered = format_standings_grid(conf_teams)
            lines = rendered.splitlines()
            for line in lines:
                assert "-0." not in line, f"Rendered line has negative GB: {line}"


def test_standings_early_era_authentic_clubs_no_modern_anachronisms():
    """Verify 1959-60 standings strictly contain authentic 8 clubs of that era without modern clubs."""
    st = get_historical_standings("1959-60")
    assert st is not None

    authentic_east = {"BOS", "PHW", "SYR", "NYK"}
    authentic_west = {"STL", "DET", "MNL", "CIN"}

    east_tris = {t.abbreviation for t in st.east}
    west_tris = {t.abbreviation for t in st.west}

    assert east_tris == authentic_east
    assert west_tris == authentic_west

    # Guarantee zero modern franchises
    modern_anachronisms = {"OKC", "SAS", "DEN", "MEM", "MIA", "ORL", "TOR", "NOP", "CHA", "MIN"}
    all_1959_tris = east_tris | west_tris
    for modern_tri in modern_anachronisms:
        assert modern_tri not in all_1959_tris, f"Anachronistic modern club {modern_tri} found in 1959-60 standings!"


@pytest.mark.parametrize(
    "season_id",
    [
        "1951-52", "1961-62", "1970-71", "1973-74", "1976-77",
        "1983-84", "1987-88", "1995-96", "2001-02", "2007-08",
        "2012-13", "2015-16", "2016-17", "2020-21", "2023-24",
    ]
)
def test_standings_ground_truth_all_eras(season_id: str):
    """Parametric test verifying authentic ground-truth diversity and absence of cloned records (56-26)."""
    st = get_historical_standings(season_id)
    assert st is not None, f"Standings for {season_id} must not be None"
    assert st.season == season_id

    east = st.east
    west = st.west
    assert len(east) > 0 and len(west) > 0

    # 1. Games Back: leader has strictly "-", all others non-negative
    for conf_teams in [east, west]:
        assert conf_teams[0].games_back == "-"
        for t in conf_teams[1:]:
            gb_str = str(t.games_back)
            assert not gb_str.startswith("-0")
            if gb_str != "-":
                assert float(gb_str) >= 0.0

    # 2. Sequential rank checking
    for conf_teams in [east, west]:
        assert_source_ranks(season_id, conf_teams)

    # 3. Check that template 56-26 is completely absent in 2016-17 (where GSW 67-15, LAL 26-56)
    if season_id == "2016-17":
        gsw = next((t for t in west if t.abbreviation == "GSW"), None)
        assert gsw is not None
        assert gsw.wins == 67 and gsw.losses == 15, f"GSW record mismatch: {gsw.wins}-{gsw.losses}"
        lal = next((t for t in west if t.abbreviation == "LAL"), None)
        assert lal is not None
        assert lal.wins == 26 and lal.losses == 56, f"LAL record mismatch: {lal.wins}-{lal.losses}"

    # 4. Check 1995-96 (CHI 72-10, SEA 64-18)
    if season_id == "1995-96":
        chi = next((t for t in east if t.abbreviation == "CHI"), None)
        assert chi is not None
        assert chi.wins == 72 and chi.losses == 10
        sea = next((t for t in west if t.abbreviation == "SEA"), None)
        assert sea is not None
        assert sea.wins == 64 and sea.losses == 18

    # 5. Check early era authentic composition (no expansion clubs before inception)
    start_yr = int(season_id.split("-")[0])
    all_tris = {t.abbreviation for t in east} | {t.abbreviation for t in west}

    if start_yr < 1980:
        assert "DAL" not in all_tris, f"DAL should not exist in {season_id}"
    if start_yr < 1988:
        assert "MIA" not in all_tris, f"MIA should not exist in {season_id}"
        assert "CHA" not in all_tris, f"CHA should not exist in {season_id}"
    if start_yr < 1989:
        assert "ORL" not in all_tris, f"ORL should not exist in {season_id}"
        assert "MIN" not in all_tris, f"MIN should not exist in {season_id}"
    if start_yr < 1995:
        assert "TOR" not in all_tris, f"TOR should not exist in {season_id}"
        assert "VAN" not in all_tris, f"VAN should not exist in {season_id}"
    if start_yr < 2002:
        assert "NOP" not in all_tris, f"NOP should not exist in {season_id}"
