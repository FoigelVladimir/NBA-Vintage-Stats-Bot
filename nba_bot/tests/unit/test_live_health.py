import pytest
from bot.domain.live_health import board_activity


def game(status="live", gid="1"):
    return dict(game_id=gid, status=status, home_team_id=10, away_team_id=20)


def box(status="final"):
    return dict(
        game_id="1",
        game_date="2026-10-12",
        status=status,
        home_team={"team_id": 10},
        away_team={"team_id": 20},
    )


def test_final_closes_delayed_live_board():
    assert board_activity([game()], "2026-10-12", {"1": box()}) == (False, True)


@pytest.mark.parametrize(
    "change",
    [
        {"game_date": "2026-10-11"},
        {"home_team": {"team_id": 99}},
        {"away_team": {"team_id": 99}},
    ],
)
def test_unrelated_protocol_cannot_close_match(change):
    assert board_activity([game()], "2026-10-12", {"1": box() | change}) == (
        True,
        False,
    )


def test_other_match_keeps_day_active():
    assert board_activity([game(), game(gid="2")], "2026-10-12", {"1": box()}) == (
        True,
        False,
    )
    assert board_activity(
        [game(), game("scheduled", "2")], "2026-10-12", {"1": box()}
    ) == (False, False)


def test_final_cannot_regress_and_empty_is_not_complete():
    assert board_activity([game("final")], "2026-10-12", {"1": box("live")}) == (
        False,
        True,
    )
    assert board_activity([], "2026-10-12", {}) == (False, False)


def test_accepted_live_activates_delayed_schedule():
    assert board_activity([game("scheduled")], "2026-10-12", {"1": box("live")}) == (
        True,
        False,
    )
