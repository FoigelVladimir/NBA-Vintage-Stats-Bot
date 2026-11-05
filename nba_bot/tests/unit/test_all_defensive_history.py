"""Unit tests for All-Defensive Teams historical registry, DTO immutability, and EraGuards."""
import pytest
from pydantic import ValidationError

from bot.analytics.rules.all_defensive_history import (
    ALL_DEFENSIVE_HISTORICAL_REGISTRY,
    get_all_defensive_team,
)
from bot.archive.keyboards import (
    ArchiveDefensiveCallback,
    ArchiveNavCallback,
    get_all_defensive_kb,
)
from bot.players.keyboards import PlayerNavCallback
from bot.schemas.archive import AllDefensiveTeamDTO, AllStarPlayerPerformanceDTO
from tests.fixtures.archive_contract import honor_periods, assert_saved_honor_identity

# Test-local view of persistent facts, never a runtime registry.
ALL_DEFENSIVE_HISTORICAL_REGISTRY = {
    period: get_all_defensive_team(period) for period in honor_periods('all_defensive')}


def test_all_defensive_team_dto_immutability():
    """Verify AllDefensiveTeamDTO is frozen and cannot be mutated."""
    p1 = AllStarPlayerPerformanceDTO(
        player_id=893,
        full_name="Michael Jordan",
        position="G",
        team_name="Chicago Bulls",
        team_abbreviation="CHI",
    )
    p2 = AllStarPlayerPerformanceDTO(
        player_id=949,
        full_name="Gary Payton",
        position="G",
        team_name="Seattle SuperSonics",
        team_abbreviation="SEA",
    )
    team = AllDefensiveTeamDTO(
        season="1995-96",
        first_team=[p1],
        second_team=[p2],
    )
    with pytest.raises(ValidationError):
        team.season = "1996-97"


def test_all_defensive_registry_completeness():
    """Verify registry covers all 58 historical seasons from 1968-69 to 2025-26."""
    assert len(ALL_DEFENSIVE_HISTORICAL_REGISTRY) >= 58
    assert "1968-69" in ALL_DEFENSIVE_HISTORICAL_REGISTRY
    assert "2023-24" in ALL_DEFENSIVE_HISTORICAL_REGISTRY
    assert "2024-25" in ALL_DEFENSIVE_HISTORICAL_REGISTRY
    assert "2025-26" in ALL_DEFENSIVE_HISTORICAL_REGISTRY


def test_all_defensive_team_player_counts():
    """Verify each season contains both 1st and 2nd teams with at least 5 players each."""
    for season, team in ALL_DEFENSIVE_HISTORICAL_REGISTRY.items():
        assert isinstance(team, AllDefensiveTeamDTO)
        assert len(team.first_team) >= 5, f"{season} 1st team has < 5 players"
        assert len(team.second_team) >= 5, f"{season} 2nd team has < 5 players"


def test_all_defensive_player_ids_validity():
    """Verify all players in 1st and 2nd defensive teams have valid positive integer IDs."""
    for season, team in ALL_DEFENSIVE_HISTORICAL_REGISTRY.items():
        for p in team.first_team + team.second_team:
            assert isinstance(p.player_id, int), f"{p.full_name} in {season} non-int ID"
            assert_saved_honor_identity(p)
            assert p.full_name, f"Player in {season} missing name"


def test_all_defensive_era_guard_pre_1968_returns_none():
    """Verify get_all_defensive_team returns None for seasons prior to inaugural 1968-69."""
    pre_era = ["1946-47", "1954-55", "1962-63", "1967-68"]
    for s in pre_era:
        assert get_all_defensive_team(s) is None, f"Season {s} should return None"


def test_all_defensive_future_and_invalid_seasons_returns_none():
    """Verify unfinalized 2026-27 and unknown seasons return None, while 2024-25 and 2025-26 return teams."""
    assert get_all_defensive_team("2024-25") is not None
    assert get_all_defensive_team("2025-26") is not None
    assert get_all_defensive_team("2026-27") is None
    assert get_all_defensive_team("invalid-season") is None


def test_all_defensive_iconic_teams_accuracy():
    """Verify iconic defensive teams match official NBA historical selections."""
    # 1995-96 1st Team
    t_96 = get_all_defensive_team("1995-96")
    assert t_96 is not None
    names_96_1st = [p.full_name for p in t_96.first_team]
    assert "Michael Jordan" in names_96_1st
    assert "Gary Payton" in names_96_1st
    assert "Scottie Pippen" in names_96_1st
    assert "Dennis Rodman" in names_96_1st
    assert "David Robinson" in names_96_1st

    # 2007-08 1st Team & 2nd Team
    t_08 = get_all_defensive_team("2007-08")
    assert t_08 is not None
    names_08_1st = [p.full_name for p in t_08.first_team]
    assert "Kobe Bryant" in names_08_1st
    assert "Kevin Garnett" in names_08_1st
    assert "Bruce Bowen" in names_08_1st
    assert "Marcus Camby" in names_08_1st
    assert "Tim Duncan" in names_08_1st
    names_08_2nd = [p.full_name for p in t_08.second_team]
    assert "Chris Paul" in names_08_2nd

    # 2023-24 1st Team
    t_23 = get_all_defensive_team("2023-24")
    assert t_23 is not None
    names_23_1st = [p.full_name for p in t_23.first_team]
    assert "Rudy Gobert" in names_23_1st
    assert "Victor Wembanyama" in names_23_1st
    assert "Bam Adebayo" in names_23_1st
    assert "Herbert Jones" in names_23_1st or "Herb Jones" in names_23_1st
    assert "Anthony Davis" in names_23_1st


def test_all_defensive_keyboard_rendering_separated_teams():
    """Verify keyboard renders separated 1st (🥇) and 2nd (🥈) buttons with proper callback."""
    t_96 = get_all_defensive_team("1995-96")
    assert t_96 is not None
    kb = get_all_defensive_kb(season_id="1995-96", def_team=t_96, decade="1990s")
    buttons = [btn for row in kb.inline_keyboard for btn in row]

    first_btn = next((b for b in buttons if "Michael Jordan" in b.text), None)
    assert first_btn is not None
    assert "🥇" in first_btn.text
    cb_data = PlayerNavCallback.unpack(first_btn.callback_data)
    assert cb_data.action == "card"
    assert "alldef_1995_96" in cb_data.back_to

    second_btn = next((b for b in buttons if "🥈" in b.text), None)
    assert second_btn is not None

    # Empty/pre-era
    kb_empty = get_all_defensive_kb(season_id="1960-61", def_team=None, decade="1960s")
    buttons_empty = [btn for row in kb_empty.inline_keyboard for btn in row]
    assert len(buttons_empty) == 2
    assert any("В карточку сезона" in b.text for b in buttons_empty)
    assert any("Главное меню" in b.text for b in buttons_empty)
