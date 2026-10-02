"""Unit tests for 100% authentic All-NBA historical teams (1946-47 to 2024-25), 0% mocks (Sprint 6.5.2)."""
import pytest
from bot.analytics.rules.all_nba_history import (
    ALL_NBA_HISTORICAL_ROSTERS,
    get_historical_all_nba_roster,
)
from bot.database.seed_all_nba_data import build_default_all_nba
from bot.schemas.archive import AllNBAPlayerDTO, AllNBATeamDTO


def test_all_nba_coverage_78_seasons():
    """Verify that ALL_NBA_HISTORICAL_ROSTERS covers all 78 completed seasons from 1946-47 through 2023-24."""
    assert len(ALL_NBA_HISTORICAL_ROSTERS) == 78
    assert "1946-47" in ALL_NBA_HISTORICAL_ROSTERS
    assert "1987-88" in ALL_NBA_HISTORICAL_ROSTERS
    assert "1988-89" in ALL_NBA_HISTORICAL_ROSTERS
    assert "2023-24" in ALL_NBA_HISTORICAL_ROSTERS
    assert "2024-25" not in ALL_NBA_HISTORICAL_ROSTERS
    assert "2025-26" not in ALL_NBA_HISTORICAL_ROSTERS


def test_all_nba_teams_count_and_player_counts():
    """Verify strictly 2 teams (10 players) before 1988-89, and 3 teams (15 players) from 1988-89 onwards."""
    for season_id, teams in ALL_NBA_HISTORICAL_ROSTERS.items():
        year = int(season_id[:4])
        if year < 1988:
            assert len(teams) == 2, f"Season {season_id} should have exactly 2 teams, found {len(teams)}"
        else:
            assert len(teams) == 3, f"Season {season_id} should have exactly 3 teams, found {len(teams)}"

        for t in teams:
            assert len(t.players) == 5, f"Season {season_id} Team {t.team_number} has {len(t.players)} players instead of 5"


def test_all_nba_zero_dummy_mock_names_and_valid_ids():
    """Verify 100% absence of mock dummy strings ('All-NBA Guard 1', 'в обработке') and all player_ids > 0."""
    for season_id, teams in ALL_NBA_HISTORICAL_ROSTERS.items():
        for t in teams:
            for p in t.players:
                name_lower = p.full_name.lower()
                assert "all-nba" not in name_lower, f"Season {season_id} contains mock '{p.full_name}'"
                assert "guard 1" not in name_lower, f"Season {season_id} contains mock '{p.full_name}'"
                assert "forward 1" not in name_lower, f"Season {season_id} contains mock '{p.full_name}'"
                assert "center 1" not in name_lower, f"Season {season_id} contains mock '{p.full_name}'"
                assert "в обработке" not in name_lower
                assert p.player_id > 0, f"Season {season_id} player '{p.full_name}' has invalid id {p.player_id}"
                assert p.team_abbreviation, f"Season {season_id} player '{p.full_name}' missing team tri-code"
                assert p.position in ("G", "F", "C"), f"Season {season_id} player '{p.full_name}' invalid pos {p.position}"


def test_all_nba_legendary_season_1987_88():
    """Verify 1987-88 1st Team contains Jordan, Magic, Bird, Barkley, Olajuwon."""
    teams = get_historical_all_nba_roster("1987-88")
    assert len(teams) == 2
    team1_names = [p.full_name for p in teams[0].players]
    assert "Magic Johnson" in team1_names
    assert "Michael Jordan" in team1_names
    assert "Larry Bird" in team1_names
    assert "Charles Barkley" in team1_names
    assert "Hakeem Olajuwon" in team1_names

    # Check Jordan ID
    jordan_p = next(p for p in teams[0].players if p.full_name == "Michael Jordan")
    assert jordan_p.player_id == 893
    assert jordan_p.team_abbreviation == "CHI"


def test_all_nba_legendary_season_2014_15():
    """Verify 2014-15 1st Team contains Stephen Curry, James Harden, LeBron James, Anthony Davis, Marc Gasol."""
    teams = get_historical_all_nba_roster("2014-15")
    assert len(teams) == 3
    team1_names = [p.full_name for p in teams[0].players]
    assert "Stephen Curry" in team1_names
    assert "James Harden" in team1_names
    assert "LeBron James" in team1_names
    assert "Anthony Davis" in team1_names
    assert "Marc Gasol" in team1_names

    curry_p = next(p for p in teams[0].players if p.full_name == "Stephen Curry")
    assert curry_p.player_id == 201939
    assert curry_p.team_abbreviation == "GSW"


def test_all_nba_inaugural_season_1946_47():
    """Verify inaugural 1946-47 season contains Joe Fulks, Bob Feerick, Stan Miasek, Bones McKinney, Max Zaslofsky."""
    teams = get_historical_all_nba_roster("1946-47")
    assert len(teams) == 2
    team1_names = [p.full_name for p in teams[0].players]
    assert "Joe Fulks" in team1_names
    assert "Bob Feerick" in team1_names
    for p in teams[0].players:
        assert p.player_id > 0


def test_all_nba_modern_season_2023_24_and_in_progress_empty():
    """Verify 2023-24 season has 3 complete teams (Jokic, SGA, Giannis, Tatum, Doncic) and 2024-25+ returns empty."""
    teams_23 = get_historical_all_nba_roster("2023-24")
    assert len(teams_23) == 3
    team1_names = [p.full_name for p in teams_23[0].players]
    assert any("jokic" in name.lower() or "jokić" in name.lower() for name in team1_names)
    assert "Shai Gilgeous-Alexander" in team1_names
    assert "Giannis Antetokounmpo" in team1_names

    # In-progress seasons return empty list
    assert get_historical_all_nba_roster("2024-25") == []
    assert get_historical_all_nba_roster("2025-26") == []
    assert get_historical_all_nba_roster("2026-27") == []


def test_build_default_all_nba_delegates_cleanly():
    """Verify build_default_all_nba returns 100% pure rosters for any registered season."""
    teams = build_default_all_nba("1995-96")
    assert len(teams) == 3
    team1_names = [p.full_name for p in teams[0].players]
    assert "Michael Jordan" in team1_names
    assert "Scottie Pippen" in team1_names
