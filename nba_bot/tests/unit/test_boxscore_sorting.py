"""Unit tests verifying deterministic box score sorting (Starters & Active Rotation first, DNP tail)."""
import pytest

from bot.schemas.scoreboard import BoxScorePlayerItemDTO, TeamBoxScoreDTO


def test_team_box_score_sorting_starters_first_rotation_by_minutes_dnp_last():
    """Verify TeamBoxScoreDTO deterministically orders all_players:

    1. Starters (is_starter == True)
    2. Rotation (is_starter == False and is_dnp == False, sorted by minutes desc, pts desc)
    3. DNP players (is_dnp == True) strictly in tail.
    """
    s1 = BoxScorePlayerItemDTO(player_id=1, player_name="Starter 1", is_starter=True, minutes="32:00", pts=25)
    s2 = BoxScorePlayerItemDTO(player_id=2, player_name="Starter 2", is_starter=True, minutes="28:00", pts=18)
    s3 = BoxScorePlayerItemDTO(player_id=3, player_name="Starter 3", is_starter=True, minutes="25:00", pts=10)
    s4 = BoxScorePlayerItemDTO(player_id=4, player_name="Starter 4", is_starter=True, minutes="20:00", pts=8)
    s5 = BoxScorePlayerItemDTO(player_id=5, player_name="Starter 5", is_starter=True, minutes="18:00", pts=6)

    # Active rotation bench players in random order
    b_short = BoxScorePlayerItemDTO(player_id=6, player_name="Bench Short", is_starter=False, minutes="10:00", pts=4)
    b_star = BoxScorePlayerItemDTO(player_id=7, player_name="Sixth Man", is_starter=False, minutes="26:00", pts=19)
    b_med1 = BoxScorePlayerItemDTO(player_id=8, player_name="Bench Med 1", is_starter=False, minutes="16:00", pts=6)
    b_med2 = BoxScorePlayerItemDTO(player_id=9, player_name="Bench Med 2", is_starter=False, minutes="16:00", pts=12)

    # Inactive / DNP bench players
    dnp1 = BoxScorePlayerItemDTO(player_id=10, player_name="DNP One", is_starter=False, is_dnp=True, minutes="DNP", pts=0)
    dnp2 = BoxScorePlayerItemDTO(player_id=11, player_name="DNP Two", is_starter=False, is_dnp=True, minutes="DNP", pts=0)

    # Pass unordered list to TeamBoxScoreDTO
    raw_players = [dnp1, b_short, s3, s1, b_star, dnp2, s5, b_med1, s2, b_med2, s4]

    team_box = TeamBoxScoreDTO(
        game_id="0012600009",
        team_id=1610612761,
        team_name="Toronto Raptors",
        team_tri="TOR",
        is_home=True,
        total_score=108,
        all_players=raw_players,
    )

    all_p = team_box.all_players
    assert len(all_p) == 11

    # Tier 1: All 5 starters appear first
    assert all(p.is_starter for p in all_p[:5])
    starters_ids = {p.player_id for p in all_p[:5]}
    assert starters_ids == {1, 2, 3, 4, 5}

    # Tier 2: Rotation bench sorted by minutes desc, then pts desc
    rotation_p = all_p[5:9]
    assert [p.player_id for p in rotation_p] == [7, 9, 8, 6]
    # Sixth Man (26m), Bench Med 2 (16m, 12p), Bench Med 1 (16m, 6p), Bench Short (10m, 4p)
    assert rotation_p[0].player_name == "Sixth Man"
    assert rotation_p[1].player_name == "Bench Med 2"
    assert rotation_p[2].player_name == "Bench Med 1"
    assert rotation_p[3].player_name == "Bench Short"

    # Tier 3: Inactive DNP strictly in tail
    dnp_tail = all_p[9:]
    assert len(dnp_tail) == 2
    assert all(p.is_dnp for p in dnp_tail)
    assert {p.player_id for p in dnp_tail} == {10, 11}


def test_pagination_page_one_always_shows_starters_and_stars_not_dnp():
    """Verify that page 1 (items 0..4) never contains DNP players when starters exist."""
    starters = [
        BoxScorePlayerItemDTO(player_id=i, player_name=f"Starter {i}", is_starter=True, minutes="25:00", pts=10)
        for i in range(1, 6)
    ]
    dnp_players = [
        BoxScorePlayerItemDTO(player_id=10 + i, player_name=f"DNP {i}", is_starter=False, is_dnp=True, minutes="DNP", pts=0)
        for i in range(5)
    ]

    team_box = TeamBoxScoreDTO(
        game_id="001",
        team_id=100,
        team_name="Test",
        team_tri="TST",
        is_home=True,
        total_score=50,
        starters=starters,
        bench=dnp_players,
    )

    page_1_players = team_box.all_players[0:5]
    assert all(not p.is_dnp for p in page_1_players)
    assert all(p.is_starter for p in page_1_players)

    page_2_players = team_box.all_players[5:10]
    assert all(p.is_dnp for p in page_2_players)
