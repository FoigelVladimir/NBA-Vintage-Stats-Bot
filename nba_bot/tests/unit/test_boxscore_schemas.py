"""Unit tests for Box Score schemas and Pydantic v2 DTOs immutability and validation."""
import math
import pytest
from pydantic import ValidationError

from bot.schemas.scoreboard import (
    BoxScorePlayerItemDTO,
    GameBoxScoreDTO,
    TeamBoxScoreDTO,
)


def test_box_score_player_item_immutability():
    """Verify BoxScorePlayerItemDTO is strictly frozen and raises on attribute mutation."""
    player = BoxScorePlayerItemDTO(
        player_id=1628369,
        player_name="Jayson Tatum",
        jersey_number="0",
        position="F",
        minutes="36:12",
        pts=32,
        reb=8,
        ast=5,
        stl=1,
        blk=1,
        fg_pct=0.525,
        plus_minus=14,
        is_starter=True,
        is_dnp=False,
    )
    with pytest.raises(ValidationError):
        player.pts = 35


def test_team_box_score_immutability_and_auto_population():
    """Verify TeamBoxScoreDTO is frozen and automatically populates all_players from starters and bench."""
    starter = BoxScorePlayerItemDTO(
        player_id=1, player_name="Starter One", is_starter=True, pts=20
    )
    bench_p = BoxScorePlayerItemDTO(
        player_id=2, player_name="Bench One", is_starter=False, pts=10
    )
    team_box = TeamBoxScoreDTO(
        game_id="0022400001",
        team_id=1610612738,
        team_name="Boston Celtics",
        team_tri="BOS",
        is_home=True,
        total_score=110,
        starters=[starter],
        bench=[bench_p],
    )

    assert len(team_box.all_players) == 2
    assert team_box.all_players[0].player_name == "Starter One"
    assert team_box.all_players[1].player_name == "Bench One"

    with pytest.raises(ValidationError):
        team_box.total_score = 115


def test_game_box_score_nested_immutability():
    """Verify GameBoxScoreDTO is frozen and correctly nests home and away team DTOs."""
    t1 = TeamBoxScoreDTO(
        game_id="01", team_id=1, team_name="T1", team_tri="T1", is_home=True, total_score=100
    )
    t2 = TeamBoxScoreDTO(
        game_id="01", team_id=2, team_name="T2", team_tri="T2", is_home=False, total_score=95
    )
    game_box = GameBoxScoreDTO(
        game_id="01",
        game_date="2026-10-24",
        status="final",
        home_team=t1,
        away_team=t2,
    )
    assert game_box.status == "final"
    assert game_box.home_team.total_score == 100
    assert game_box.away_team.total_score == 95

    with pytest.raises(ValidationError):
        game_box.status = "live"


def test_box_score_player_minutes_formats():
    """Verify DTO supports various real-world minutes formats ('34:12', '12', 'DNP')."""
    p1 = BoxScorePlayerItemDTO(player_id=1, player_name="P1", minutes="34:12")
    p2 = BoxScorePlayerItemDTO(player_id=2, player_name="P2", minutes="12")
    p3 = BoxScorePlayerItemDTO(player_id=3, player_name="P3", minutes="DNP", is_dnp=True)

    assert p1.minutes == "34:12"
    assert p2.minutes == "12"
    assert p3.minutes == "DNP"
    assert p3.is_dnp is True


def test_box_score_player_dnp_defaults():
    """Verify defaults for player records without played minutes."""
    p_dnp = BoxScorePlayerItemDTO(player_id=10, player_name="Inactive Player", is_dnp=True)
    assert p_dnp.pts == 0
    assert p_dnp.reb == 0
    assert p_dnp.ast == 0
    assert p_dnp.fg_pct is None
    assert p_dnp.plus_minus is None
    assert p_dnp.is_starter is False


def test_box_score_optional_fields_plus_minus_and_fg():
    """Verify fg_pct and plus_minus accept both explicit values and None."""
    p = BoxScorePlayerItemDTO(
        player_id=11,
        player_name="Player Eleven",
        fg_pct=0.450,
        plus_minus=-5,
    )
    assert p.fg_pct == 0.450
    assert p.plus_minus == -5

    p_none = BoxScorePlayerItemDTO(
        player_id=12,
        player_name="Player Twelve",
        fg_pct=None,
        plus_minus=None,
    )
    assert p_none.fg_pct is None
    assert p_none.plus_minus is None


def test_pagination_total_pages_calculation():
    """Verify total pages calculation for 0, 5, 12, and 15 players with per_page=5."""
    per_page = 5

    def get_pages(count: int) -> int:
        return max(1, math.ceil(count / per_page)) if count > 0 else 1

    assert get_pages(0) == 1
    assert get_pages(5) == 1
    assert get_pages(6) == 2
    assert get_pages(12) == 3
    assert get_pages(15) == 3


def test_team_box_score_reverse_split_from_all_players():
    """Verify that when only all_players is supplied, starters and bench are correctly populated."""
    p1 = BoxScorePlayerItemDTO(player_id=1, player_name="Starter", is_starter=True)
    p2 = BoxScorePlayerItemDTO(player_id=2, player_name="Bench", is_starter=False)
    team_box = TeamBoxScoreDTO(
        game_id="02",
        team_id=10,
        team_name="Team Ten",
        team_tri="TEN",
        is_home=False,
        total_score=90,
        all_players=[p1, p2],
    )
    assert len(team_box.starters) == 1
    assert len(team_box.bench) == 1
    assert team_box.starters[0].player_name == "Starter"
    assert team_box.bench[0].player_name == "Bench"
