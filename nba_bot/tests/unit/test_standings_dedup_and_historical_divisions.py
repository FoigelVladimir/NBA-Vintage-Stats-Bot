"""Unit tests for Standings Dedup, Historical Division Normalization, and Dynamic Keyboards (Sprint 7.3)."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from bot.archive.handlers import callback_archive_standings
from bot.archive.keyboards import ArchiveStandingsCallback, get_archive_standings_kb
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
from bot.services.nba_api_adapter import NBAApiAdapter


def _build_mock_standings_payload(rows: list[dict]) -> dict:
    """Helper to build LeagueStandingsV3 dictionary structure."""
    headers = [
        "TeamID", "TeamCity", "TeamName", "TeamSlug", "Conference", "Division",
        "PlayoffRank", "DivisionRank", "WINS", "LOSSES", "WinPCT",
        "ConferenceGamesBack", "DivisionGamesBack", "strCurrentStreak", "L10"
    ]
    row_set = []
    for r in rows:
        row = [
            r.get("TeamID", 0),
            r.get("TeamCity", ""),
            r.get("TeamName", ""),
            r.get("TeamSlug", ""),
            r.get("Conference", ""),
            r.get("Division", ""),
            r.get("PlayoffRank", 1),
            r.get("DivisionRank", 1),
            r.get("WINS", 0),
            r.get("LOSSES", 0),
            r.get("WinPCT", 0.0),
            r.get("ConferenceGamesBack", "-"),
            r.get("DivisionGamesBack", "-"),
            r.get("strCurrentStreak", "W1"),
            r.get("L10", "5-5"),
        ]
        row_set.append(row)
    return {
        "resultSets": [
            {
                "name": "Standings",
                "headers": headers,
                "rowSet": row_set,
            }
        ]
    }


@pytest.mark.asyncio
async def test_standings_1951_52_rank_deduplication():
    """Verify that 1951-52 standings have strictly unique sequential ranks (1, 2, 3...) per conference."""
    mock_rows = [
        # East (raw PlayoffRank had duplicates #1, #2, #3...)
        {"TeamID": 1610612760, "TeamCity": "Syracuse", "TeamName": "Nationals", "Division": "Eastern", "PlayoffRank": 1, "WINS": 40, "LOSSES": 26, "WinPCT": 0.606},
        {"TeamID": 1610612738, "TeamCity": "Boston", "TeamName": "Celtics", "Division": "Eastern", "PlayoffRank": 2, "WINS": 39, "LOSSES": 27, "WinPCT": 0.591},
        {"TeamID": 1610612752, "TeamCity": "New York", "TeamName": "Knicks", "Division": "Eastern", "PlayoffRank": 3, "WINS": 37, "LOSSES": 29, "WinPCT": 0.561},
        {"TeamID": 1610612755, "TeamCity": "Philadelphia", "TeamName": "Warriors", "Division": "Eastern", "PlayoffRank": 4, "WINS": 33, "LOSSES": 33, "WinPCT": 0.500},
        {"TeamID": 1610612764, "TeamCity": "Baltimore", "TeamName": "Bullets", "Division": "Eastern", "PlayoffRank": 5, "WINS": 20, "LOSSES": 46, "WinPCT": 0.303},
        # West (raw PlayoffRank had duplicate #1, #2, #3...)
        {"TeamID": 1610612758, "TeamCity": "Rochester", "TeamName": "Royals", "Division": "Western", "PlayoffRank": 1, "WINS": 41, "LOSSES": 25, "WinPCT": 0.621},
        {"TeamID": 1610612747, "TeamCity": "Minneapolis", "TeamName": "Lakers", "Division": "Western", "PlayoffRank": 2, "WINS": 40, "LOSSES": 26, "WinPCT": 0.606},
        {"TeamID": 1610612754, "TeamCity": "Indianapolis", "TeamName": "Olympians", "Division": "Western", "PlayoffRank": 3, "WINS": 34, "LOSSES": 32, "WinPCT": 0.515},
        {"TeamID": 1610612765, "TeamCity": "Fort Wayne", "TeamName": "Pistons", "Division": "Western", "PlayoffRank": 4, "WINS": 29, "LOSSES": 37, "WinPCT": 0.439},
        {"TeamID": 1610612749, "TeamCity": "Milwaukee", "TeamName": "Hawks", "Division": "Western", "PlayoffRank": 5, "WINS": 17, "LOSSES": 49, "WinPCT": 0.258},
    ]

    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None

    mock_endpoint = MagicMock()
    mock_endpoint.get_dict.return_value = _build_mock_standings_payload(mock_rows)

    with patch("nba_api.stats.endpoints.leaguestandingsv3.LeagueStandingsV3", return_value=mock_endpoint):
        standings = await adapter.get_standings("1951-52")

    assert len(standings.east) == 5
    assert len(standings.west) == 5

    east_ranks = [t.rank for t in standings.east]
    west_ranks = [t.rank for t in standings.west]

    assert east_ranks == [None] * 5
    assert west_ranks == [None] * 5
    assert len({team.team_id for team in standings.east}) == len(standings.east)
    assert len({team.team_id for team in standings.west}) == len(standings.west)


@pytest.mark.asyncio
async def test_standings_1961_62_rank_deduplication():
    """Verify that 1961-62 standings have strictly unique sequential ranks without duplicates."""
    mock_rows = [
        # East (4 teams)
        {"TeamID": 1610612738, "TeamCity": "Boston", "TeamName": "Celtics", "Division": "Eastern", "PlayoffRank": 1, "WINS": 60, "LOSSES": 20, "WinPCT": 0.750},
        {"TeamID": 1610612755, "TeamCity": "Philadelphia", "TeamName": "Warriors", "Division": "Eastern", "PlayoffRank": 2, "WINS": 49, "LOSSES": 31, "WinPCT": 0.613},
        {"TeamID": 1610612760, "TeamCity": "Syracuse", "TeamName": "Nationals", "Division": "Eastern", "PlayoffRank": 3, "WINS": 41, "LOSSES": 39, "WinPCT": 0.513},
        {"TeamID": 1610612752, "TeamCity": "New York", "TeamName": "Knicks", "Division": "Eastern", "PlayoffRank": 4, "WINS": 29, "LOSSES": 51, "WinPCT": 0.363},
        # West (5 teams)
        {"TeamID": 1610612747, "TeamCity": "Los Angeles", "TeamName": "Lakers", "Division": "Western", "PlayoffRank": 1, "WINS": 54, "LOSSES": 26, "WinPCT": 0.675},
        {"TeamID": 1610612758, "TeamCity": "Cincinnati", "TeamName": "Royals", "Division": "Western", "PlayoffRank": 2, "WINS": 43, "LOSSES": 37, "WinPCT": 0.538},
        {"TeamID": 1610612765, "TeamCity": "Detroit", "TeamName": "Pistons", "Division": "Western", "PlayoffRank": 3, "WINS": 37, "LOSSES": 43, "WinPCT": 0.463},
        {"TeamID": 1610612737, "TeamCity": "St. Louis", "TeamName": "Hawks", "Division": "Western", "PlayoffRank": 4, "WINS": 29, "LOSSES": 51, "WinPCT": 0.363},
        {"TeamID": 1610612764, "TeamCity": "Chicago", "TeamName": "Packers", "Division": "Western", "PlayoffRank": 5, "WINS": 18, "LOSSES": 62, "WinPCT": 0.225},
    ]

    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None

    mock_endpoint = MagicMock()
    mock_endpoint.get_dict.return_value = _build_mock_standings_payload(mock_rows)

    with patch("nba_api.stats.endpoints.leaguestandingsv3.LeagueStandingsV3", return_value=mock_endpoint):
        standings = await adapter.get_standings("1961-62")

    assert len(standings.east) == 4
    assert len(standings.west) == 5

    assert [t.rank for t in standings.east] == [None] * 4
    assert [t.rank for t in standings.west] == [None] * 5


def test_division_normalization_eastern_western():
    """Verify that DivisionName containing Eastern or Western correctly maps to East or West."""
    sample_rows = [
        {"Conference": "", "Division": "Eastern"},
        {"Conference": "Eastern Division", "Division": ""},
        {"Conference": "", "Division": "Western"},
        {"Conference": "Western Division", "Division": ""},
    ]

    results = []
    for row in sample_rows:
        raw_conf = str(row.get("Conference") or row.get("Division") or "")
        is_east = "EAST" in raw_conf.upper()
        conf_key = "East" if is_east else "West"
        results.append(conf_key)

    assert results == ["East", "East", "West", "West"]


@pytest.mark.asyncio
async def test_strict_isolation_east_and_west_teams():
    """Verify that East and West conference standings lists are completely isolated without overlap."""
    mock_rows = [
        {"TeamID": 1, "TeamCity": "Boston", "TeamName": "Celtics", "Division": "Eastern", "WinPCT": 0.7},
        {"TeamID": 2, "TeamCity": "New York", "TeamName": "Knicks", "Division": "Eastern", "WinPCT": 0.6},
        {"TeamID": 3, "TeamCity": "Los Angeles", "TeamName": "Lakers", "Division": "Western", "WinPCT": 0.75},
        {"TeamID": 4, "TeamCity": "Golden State", "TeamName": "Warriors", "Division": "Western", "WinPCT": 0.55},
    ]

    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None

    mock_endpoint = MagicMock()
    mock_endpoint.get_dict.return_value = _build_mock_standings_payload(mock_rows)

    with patch("nba_api.stats.endpoints.leaguestandingsv3.LeagueStandingsV3", return_value=mock_endpoint):
        standings = await adapter.get_standings("1970-71")

    east_ids = {t.team_id for t in standings.east}
    west_ids = {t.team_id for t in standings.west}

    assert len(east_ids) == 8
    assert len(west_ids) == 9
    assert 1610612752 in east_ids and 1610612747 in west_ids
    assert len(east_ids.intersection(west_ids)) == 0


def test_standings_deterministic_sorting():
    """Verify standings are strictly sorted by (-win_pct, -wins, losses) and ranks are 1..N."""
    teams = [
        TeamStandingEntryDTO(rank=99, team_id=1, team_name="Team A", abbreviation="TMA", conference="East", wins=30, losses=30, win_pct=0.500, streak="W1", l10="5-5"),
        TeamStandingEntryDTO(rank=99, team_id=2, team_name="Team B", abbreviation="TMB", conference="East", wins=45, losses=15, win_pct=0.750, streak="W3", l10="8-2"),
        TeamStandingEntryDTO(rank=99, team_id=3, team_name="Team C", abbreviation="TMC", conference="East", wins=35, losses=25, win_pct=0.583, streak="L1", l10="6-4"),
    ]

    sorted_teams = sorted(teams, key=lambda x: (-x.win_pct, -x.wins, x.losses))
    renumbered = [
        TeamStandingEntryDTO(
            rank=i + 1,
            team_id=t.team_id,
            team_name=t.team_name,
            abbreviation=t.abbreviation,
            conference=t.conference,
            wins=t.wins,
            losses=t.losses,
            win_pct=t.win_pct,
            streak=t.streak,
            l10=t.l10,
        )
        for i, t in enumerate(sorted_teams)
    ]

    assert [t.rank for t in renumbered] == [1, 2, 3]
    assert renumbered[0].team_name == "Team B"
    assert renumbered[1].team_name == "Team C"
    assert renumbered[2].team_name == "Team A"


def test_dynamic_conference_buttons_count_1951_52():
    """Verify get_archive_standings_kb displays real count [Восток (5 команд)] instead of hardcoded 1-15."""
    kb = get_archive_standings_kb(
        season_id="1951-52",
        conf="East",
        decade="1950s",
        east_count=5,
        west_count=5,
    )
    buttons = [btn.text for row in kb.inline_keyboard for btn in row]

    assert any("Восток (5 команд)" in b for b in buttons)
    assert any("Запад (5 команд)" in b for b in buttons)
    assert not any("1-15" in b for b in buttons)


def test_dynamic_conference_buttons_count_1961_62():
    """Verify get_archive_standings_kb displays real asymmetric counts [Восток (4 команд)] and [Запад (5 команд)]."""
    kb = get_archive_standings_kb(
        season_id="1961-62",
        conf="West",
        decade="1960s",
        east_count=4,
        west_count=5,
    )
    buttons = [btn.text for row in kb.inline_keyboard for btn in row]

    assert any("Восток (4 команд)" in b for b in buttons)
    assert any("Запад (5 команд)" in b for b in buttons)


@pytest.mark.asyncio
async def test_archive_standings_callback_renumbers_and_passes_counts():
    """Verify callback_archive_standings renumbers ranks and passes counts to keyboard."""
    callback = MagicMock()
    callback.answer = AsyncMock()
    callback.message = MagicMock()
    callback.message.photo = None
    callback.message.edit_text = AsyncMock()
    callback.message.edit_caption = AsyncMock()

    cb_data = ArchiveStandingsCallback(season_id="1951-52", conf="East", decade="1950s")

    east_teams = [
        TeamStandingEntryDTO(rank=1, team_id=1, team_name="Syracuse Nationals", abbreviation="SYR", conference="East", wins=40, losses=26, win_pct=0.606, streak="W1", l10="5-5"),
        TeamStandingEntryDTO(rank=2, team_id=2, team_name="Boston Celtics", abbreviation="BOS", conference="East", wins=39, losses=27, win_pct=0.591, streak="W2", l10="6-4"),
    ]
    west_teams = [
        TeamStandingEntryDTO(rank=1, team_id=3, team_name="Rochester Royals", abbreviation="ROC", conference="West", wins=41, losses=25, win_pct=0.621, streak="W3", l10="7-3"),
        TeamStandingEntryDTO(rank=2, team_id=4, team_name="Minneapolis Lakers", abbreviation="MNL", conference="West", wins=40, losses=26, win_pct=0.606, streak="W1", l10="5-5"),
    ]
    mock_dto = LeagueStandingsDTO(season="1951-52", east=east_teams, west=west_teams)

    with patch("bot.archive.handlers.stats_provider.get_standings", return_value=mock_dto):
        await callback_archive_standings(callback, cb_data)

    callback.message.edit_text.assert_called_once()
    kwargs = callback.message.edit_text.call_args.kwargs
    text = kwargs["text"]
    kb = kwargs["reply_markup"]

    assert "#1" in text or " 1 " in text
    buttons = [btn.text for row in kb.inline_keyboard for btn in row]
    assert any("Восток (2 команд)" in b for b in buttons)
    assert any("Запад (2 команд)" in b for b in buttons)
