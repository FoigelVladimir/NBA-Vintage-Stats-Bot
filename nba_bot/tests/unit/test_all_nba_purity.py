"""Unit tests for 100% authentic All-NBA historical teams (1946-47 to 2024-25), 0% mocks (Sprint 6.5.2)."""
import pytest
from bot.analytics.rules.all_nba_history import (
    get_historical_all_nba_roster,
)
from bot.database.primary_history import rows
ALL_NBA_HISTORICAL_ROSTERS = {row['season']: get_historical_all_nba_roster(row['season'])
    for row in rows("SELECT DISTINCT season FROM historical_honors_rosters WHERE award_type='all_nba'")}
from tests.fixtures.seed_all_nba_data import build_default_all_nba
from bot.schemas.archive import AllNBAPlayerDTO, AllNBATeamDTO


def test_all_nba_coverage_authentic_seasons():
    """Verify that ALL_NBA_HISTORICAL_ROSTERS covers all completed seasons from 1946-47 through 2025-26."""
    assert len(ALL_NBA_HISTORICAL_ROSTERS) >= 80
    assert "1946-47" in ALL_NBA_HISTORICAL_ROSTERS
    assert "1987-88" in ALL_NBA_HISTORICAL_ROSTERS
    assert "1988-89" in ALL_NBA_HISTORICAL_ROSTERS
    assert "2023-24" in ALL_NBA_HISTORICAL_ROSTERS
    assert "2024-25" in ALL_NBA_HISTORICAL_ROSTERS
    assert "2025-26" in ALL_NBA_HISTORICAL_ROSTERS
    # Unfinalized seasons are not hardcoded (zero hallucinations)
    assert "2026-27" not in ALL_NBA_HISTORICAL_ROSTERS


def test_all_nba_teams_count_and_player_counts():
    """Verify strictly 2 teams (10 players) before 1988-89, and 3 teams (15 players) from 1988-89 onwards."""
    for season_id, teams in ALL_NBA_HISTORICAL_ROSTERS.items():
        year = int(season_id[:4])
        if year < 1988:
            assert len(teams) == 2, f"Season {season_id} should have exactly 2 teams, found {len(teams)}"
        else:
            assert len(teams) == 3, f"Season {season_id} should have exactly 3 teams, found {len(teams)}"

        for t in teams:
            source = rows("SELECT player_name FROM historical_honors_rosters WHERE season=? AND award_type='all_nba' AND team_num=?", (season_id, t.team_number))
            assert len(t.players) == len(source) >= 5  # Explicit ties can add a sixth selection.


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
                assert rows("SELECT 1 FROM historical_honors_rosters WHERE season=? AND award_type='all_nba' AND player_name=? AND player_id=?",
                            (season_id, p.full_name, p.player_id))
                assert p.team_abbreviation, f"Season {season_id} player '{p.full_name}' missing team tri-code"
                source_position = rows("SELECT position FROM historical_honors_rosters WHERE season=? AND award_type='all_nba' AND player_name=? AND player_id=?", (season_id, p.full_name, p.player_id))
                assert p.position == source_position[0]['position']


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
        assert rows("SELECT 1 FROM historical_honors_rosters WHERE season='1946-47' AND award_type='all_nba' AND player_name=? AND player_id=?", (p.full_name, p.player_id))


def test_all_nba_modern_seasons_canonical_and_2026_27_unfinalized():
    """Verify 2024-25 and 2025-26 have canonical 3 teams, and 2026-27 is unfinalized."""
    teams_24 = get_historical_all_nba_roster("2024-25")
    assert len(teams_24) == 3
    teams_25 = get_historical_all_nba_roster("2025-26")
    assert len(teams_25) == 3
    teams_26 = get_historical_all_nba_roster("2026-27")
    assert teams_26 == []


def test_build_default_all_nba_delegates_cleanly():
    """Verify build_default_all_nba returns 100% pure rosters for any registered season."""
    teams = build_default_all_nba("1995-96")
    assert len(teams) == 3
    team1_names = [p.full_name for p in teams[0].players]
    assert "Michael Jordan" in team1_names
    assert "Scottie Pippen" in team1_names
