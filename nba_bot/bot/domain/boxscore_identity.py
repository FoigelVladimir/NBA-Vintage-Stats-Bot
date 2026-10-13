"""Game-local continuity for corrected external roster IDs, never catalogue links."""

from collections import Counter
from typing import Any

from bot.schemas.sync import SnapshotInput, StoredSnapshot


def _minutes(value: Any) -> int | None:
    try:
        minutes, seconds = str(value).split(":")
        return int(minutes) * 60 + int(seconds)
    except (ValueError, TypeError):
        return None


def _identity(player: dict[str, Any]) -> tuple[str, str]:
    return (
        str(player.get("player_name", "")).strip().casefold(),
        str(player.get("jersey_number", "")).strip(),
    )


def roster_id_changes(
    observation: SnapshotInput,
    previous: StoredSnapshot | None,
) -> list[dict[str, Any]]:
    """Require unique roster identity, official web provenance and stat continuity.

    Only external opponents/high-range external person IDs qualify. NBA player
    IDs cannot be silently reassigned, and this creates no persistent alias.
    """
    if previous is None or observation.kind != "get_game_box_score":
        return []
    for snapshot in (previous, observation):
        if snapshot.source_version != "stats-web-v3" or not any(
            r.get("source") == "nba_web_boxscore"
            and r.get("http_status") == 200
            and len(str(r.get("sha256", ""))) == 64
            for r in snapshot.payload.get("responses", [])
        ):
            return []
    old, new = previous.payload.get("value", {}), observation.payload.get("value", {})
    if not old.get("game_id") or old.get("game_id") != new.get("game_id"):
        return []
    if old.get("game_date") != new.get("game_date"):
        return []
    changes: list[dict[str, Any]] = []
    counters = (
        "pts",
        "reb",
        "ast",
        "stl",
        "blk",
        "fgm",
        "fga",
        "fg3m",
        "fg3a",
        "ftm",
        "fta",
        "tov",
        "oreb",
        "dreb",
        "pf",
    )
    for side in ("home_team", "away_team"):
        prior, current = old.get(side, {}), new.get(side, {})
        team_id = prior.get("team_id")
        if not isinstance(team_id, int) or team_id != current.get("team_id"):
            return []
        if 1610612700 <= team_id <= 1610612800:
            continue
        before, after = prior.get("all_players", []), current.get("all_players", [])
        old_ids = {p.get("player_id") for p in before}
        new_ids = {p.get("player_id") for p in after}
        before_names, after_names = (
            Counter(map(_identity, before)),
            Counter(map(_identity, after)),
        )
        for player in before:
            old_id = player.get("player_id")
            name = _identity(player)
            if (
                old_id in new_ids
                or not isinstance(old_id, int)
                or old_id < 100_000_000
                or not all(name)
                or before_names[name] != 1
                or after_names[name] != 1
            ):
                continue
            candidate = next(p for p in after if _identity(p) == name)
            new_id = candidate.get("player_id")
            if not isinstance(new_id, int) or new_id < 100_000_000 or new_id in old_ids:
                continue
            old_minutes, new_minutes = (
                _minutes(player.get("minutes")),
                _minutes(candidate.get("minutes")),
            )
            if (
                old_minutes is None
                or new_minutes is None
                or new_minutes < old_minutes
                or player.get("is_dnp")
                or candidate.get("is_dnp")
                or player.get("is_starter") != candidate.get("is_starter")
            ):
                continue
            if not all(
                isinstance(player.get(k), (int, float))
                and isinstance(candidate.get(k), (int, float))
                and candidate[k] >= player[k]
                for k in counters
            ):
                continue
            changes.append(
                {
                    "side": side,
                    "team_id": team_id,
                    "old_id": old_id,
                    "new_id": new_id,
                    "scope": "game_roster_only",
                    "basis": "unique_name_jersey_and_cumulative_stat_continuity",
                }
            )
    return changes


def attest_roster_id_changes(
    observation: SnapshotInput,
    previous: StoredSnapshot | None,
) -> SnapshotInput:
    changes = roster_id_changes(observation, previous)
    if not changes:
        return observation
    return observation.model_copy(
        update={
            "payload": {
                **observation.payload,
                "boxscore_identity_transitions": changes,
            }
        }
    )


def previous_boxscore_fields(
    fields: frozenset[str],
    observation: SnapshotInput,
    previous: StoredSnapshot | None,
) -> frozenset[str]:
    for change in roster_id_changes(observation, previous):
        before = f"value.{change['side']}.all_players[{change['old_id']}]."
        after = f"value.{change['side']}.all_players[{change['new_id']}]."
        fields = frozenset(
            after + f[len(before) :] if f.startswith(before) else f for f in fields
        )
    return fields
