"""Effective activity of a stored schedule, without I/O or freshness mutation."""

from collections.abc import Mapping, Sequence
from typing import Any


def board_activity(
    games: Sequence[Mapping[str, Any]],
    day: str | None,
    protocols: Mapping[str, Mapping[str, Any]],
) -> tuple[bool, bool]:
    """Use accepted web phases with matching game, date and both teams.

    A final protocol closes only its own match; another live/scheduled game
    still requires the schedule's regular freshness checks.
    """
    phases = []
    rank = {"scheduled": 1, "live": 2, "final": 3}
    for game in games:
        phase = game.get("status")
        box = protocols.get(str(game.get("game_id", "")))
        if box is not None and (
            box.get("game_id") == game.get("game_id")
            and box.get("game_date") == day
            and game.get("home_team_id") is not None
            and game.get("away_team_id") is not None
            and box.get("home_team", {}).get("team_id") == game.get("home_team_id")
            and box.get("away_team", {}).get("team_id") == game.get("away_team_id")
            and box.get("status") in ("live", "final")
            and rank.get(str(box.get("status")), 0) >= rank.get(str(phase), 0)
        ):
            phase = box["status"]
        phases.append(phase)
    return "live" in phases, bool(phases) and all(p == "final" for p in phases)
