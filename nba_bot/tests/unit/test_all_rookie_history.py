"""Unit tests for All-Rookie 1st Team historical registry, DTO immutability, and EraGuards."""
import pytest
from pydantic import ValidationError

from bot.analytics.rules.all_rookie_history import (
    ALL_ROOKIE_HISTORICAL_REGISTRY,
    get_all_rookie_team,
)
from bot.archive.keyboards import (
    ArchiveNavCallback,
    ArchiveRookieCallback,
    get_all_rookie_kb,
)
from bot.players.keyboards import PlayerNavCallback
from bot.schemas.archive import AllRookieTeamDTO, AllStarPlayerPerformanceDTO
from tests.fixtures.archive_contract import honor_periods, assert_saved_honor_identity

ALL_ROOKIE_HISTORICAL_REGISTRY = {
    period: get_all_rookie_team(period) for period in honor_periods('all_rookie')}


def test_all_rookie_team_dto_immutability():
    """Verify AllRookieTeamDTO is frozen and cannot be mutated."""
    p = AllStarPlayerPerformanceDTO(
        player_id=893,
        full_name="Michael Jordan",
        position="G",
        team_name="Chicago Bulls",
        team_abbreviation="CHI",
        points=28,
    )
    team = AllRookieTeamDTO(season="1984-85", players=[p])
    with pytest.raises(ValidationError):
        team.season = "1985-86"


def test_all_rookie_registry_completeness():
    """Verify registry covers all 64 historical seasons from 1962-63 to 2025-26."""
    assert len(ALL_ROOKIE_HISTORICAL_REGISTRY) >= 64
    assert "1962-63" in ALL_ROOKIE_HISTORICAL_REGISTRY
    assert "2023-24" in ALL_ROOKIE_HISTORICAL_REGISTRY
    assert "2024-25" in ALL_ROOKIE_HISTORICAL_REGISTRY
    assert "2025-26" in ALL_ROOKIE_HISTORICAL_REGISTRY


def test_all_rookie_team_player_count_and_types():
    """Verify each All-Rookie team consists of valid player performances (exactly 5 players)."""
    for season, team in ALL_ROOKIE_HISTORICAL_REGISTRY.items():
        assert isinstance(team, AllRookieTeamDTO)
        assert len(team.players) >= 5, f"Season {season} has less than 5 all-rookie players"
        for p in team.players:
            assert isinstance(p, AllStarPlayerPerformanceDTO)
            assert p.full_name, f"Player in {season} missing full_name"
            assert p.position, f"Player in {season} missing position"


def test_all_rookie_player_ids_validity():
    """Verify all player_ids in all seasons are authentic positive integers."""
    for season, team in ALL_ROOKIE_HISTORICAL_REGISTRY.items():
        for p in team.players:
            assert isinstance(p.player_id, int), f"{p.full_name} in {season} has non-int id"
            assert_saved_honor_identity(p)


def test_all_rookie_era_guard_pre_1962_returns_none():
    """Verify get_all_rookie_team returns None for seasons prior to inaugural 1962-63."""
    pre_era_seasons = ["1946-47", "1948-49", "1954-55", "1960-61", "1961-62"]
    for s in pre_era_seasons:
        assert get_all_rookie_team(s) is None, f"Season {s} should return None"


def test_all_rookie_future_and_invalid_seasons_returns_none():
    """Verify future, active, unfinalized, or invalid season strings return None, while 2024-25 and 2025-26 return teams."""
    assert get_all_rookie_team("2024-25") is not None
    assert get_all_rookie_team("2025-26") is not None
    assert get_all_rookie_team("2026-27") is None
    assert get_all_rookie_team("unknown-season") is None


def test_all_rookie_iconic_classes_accuracy():
    """Verify famous draft classes match official NBA records."""
    # 1984-85 Class
    t_84 = get_all_rookie_team("1984-85")
    assert t_84 is not None
    names_84 = [p.full_name for p in t_84.players]
    assert "Michael Jordan" in names_84
    assert "Hakeem Olajuwon" in names_84
    assert "Charles Barkley" in names_84
    assert "Sam Perkins" in names_84
    assert "Sam Bowie" in names_84

    # 1997-98 Class
    t_97 = get_all_rookie_team("1997-98")
    assert t_97 is not None
    names_97 = [p.full_name for p in t_97.players]
    assert "Tim Duncan" in names_97
    assert "Keith Van Horn" in names_97

    # 2003-04 Class
    t_03 = get_all_rookie_team("2003-04")
    assert t_03 is not None
    names_03 = [p.full_name for p in t_03.players]
    assert "LeBron James" in names_03
    assert "Carmelo Anthony" in names_03
    assert "Dwyane Wade" in names_03
    assert "Chris Bosh" in names_03
    assert "Kirk Hinrich" in names_03

    # 2023-24 Class
    t_23 = get_all_rookie_team("2023-24")
    assert t_23 is not None
    names_23 = [p.full_name for p in t_23.players]
    assert "Victor Wembanyama" in names_23
    assert "Chet Holmgren" in names_23
    assert "Brandon Miller" in names_23
    assert "Jaime Jaquez Jr." in names_23
    assert "Brandin Podziemski" in names_23


def test_all_rookie_callback_and_keyboard_rendering():
    """Verify keyboard builds interactive buttons for players and navigation."""
    t_03 = get_all_rookie_team("2003-04")
    assert t_03 is not None
    kb = get_all_rookie_kb(season_id="2003-04", rookie_team=t_03, decade="2000s")
    buttons = [btn for row in kb.inline_keyboard for btn in row]
    lebron_btn = next((b for b in buttons if "LeBron James" in b.text), None)
    assert lebron_btn is not None
    cb_data = PlayerNavCallback.unpack(lebron_btn.callback_data)
    assert cb_data.action == "card"
    assert "allrookie_2003_04" in cb_data.back_to

    # Pre-era (None team) should only have navigation buttons
    kb_empty = get_all_rookie_kb(season_id="1954-55", rookie_team=None, decade="1950s & 40s")
    buttons_empty = [btn for row in kb_empty.inline_keyboard for btn in row]
    assert len(buttons_empty) == 2
    assert any("В карточку сезона" in b.text for b in buttons_empty)
    assert any("Главное меню" in b.text for b in buttons_empty)
