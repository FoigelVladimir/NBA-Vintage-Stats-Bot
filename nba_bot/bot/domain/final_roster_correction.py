"""Narrow evidence rule for an official correction of an impossible LIVE roster."""

from datetime import timedelta
from typing import Any

from bot.schemas.sync import SnapshotInput, StoredSnapshot


def _official(snapshot: SnapshotInput) -> bool:
    return (
        snapshot.kind == "get_game_box_score"
        and snapshot.source_version == "stats-web-v3"
        and snapshot.coverage_status == "complete"
        and snapshot.verification_status != "disputed"
        and any(
            r.get("source") == "nba_web_boxscore"
            and r.get("http_status") == 200
            and len(str(r.get("sha256", ""))) == 64
            for r in snapshot.payload.get("responses", [])
        )
    )


def _seconds(player: dict[str, Any]) -> int | None:
    if player.get("is_dnp") is True:
        return 0 if player.get("minutes") == "DNP" else None
    try:
        minutes, seconds = str(player["minutes"]).split(":")
        m, s = int(minutes), int(seconds)
        return m * 60 + s if m >= 0 and 0 <= s < 60 else None
    except (KeyError, ValueError, TypeError):
        return None


def _team_seconds(players: list[dict[str, Any]]) -> int | None:
    values = [_seconds(p) for p in players]
    return sum(v for v in values if v is not None) if None not in values else None


def final_roster_corrections(
    observation: SnapshotInput,
    previous: StoredSnapshot | None,
    confirmation: StoredSnapshot | None,
) -> list[dict[str, Any]]:
    """Require repeated FINAL, conserved minutes/points and impossible old minutes.

    A repeated response alone never authorizes removing a played participant.
    This does not change catalogue identities or carry LIVE stats into FINAL.
    """
    if previous is None or confirmation is None:
        return []
    if not all(_official(s) for s in (previous, confirmation, observation)):
        return []
    if (
        previous.game_status != "live"
        or observation.game_status != "final"
        or confirmation.game_status != "final"
        or confirmation.data_key != observation.data_key
        or not timedelta(seconds=60)
        <= observation.fetched_at - confirmation.fetched_at
        <= timedelta(days=1)
    ):
        return []
    old, new, confirmed = (
        s.payload.get("value", {}) for s in (previous, observation, confirmation)
    )
    if not new.get("game_id", "").startswith(("001", "002", "004")):
        return []
    if any(old.get(k) != new.get(k) for k in ("game_id", "game_date")):
        return []
    # Compare all sporting facts, not HTML hashes or per-fetch metadata.
    ignored = {"fetched_at", "snapshot_id", "is_stale"}
    if {k: v for k, v in new.items() if k not in ignored} != {
        k: v for k, v in confirmed.items() if k not in ignored
    }:
        return []
    changes: list[dict[str, Any]] = []
    for side in ("home_team", "away_team"):
        before, after = old.get(side, {}), new.get(side, {})
        if before.get("team_id") != after.get("team_id"):
            return []
        players = after.get("all_players", [])
        ids = [p.get("player_id") for p in players]
        if not players or None in ids or len(set(ids)) != len(ids):
            return []
        # Five players over 48 minutes plus any completed five-minute overtimes.
        ot = after.get("ot", [])
        if not isinstance(ot, list):
            return []
        expected = 5 * (48 + 5 * len(ot)) * 60
        seconds = _team_seconds(players)
        if seconds is None or abs(seconds - expected) > 2:
            return []
        if sum(p.get("pts", 0) for p in players) != after.get("total_score"):
            return []
        removed = [
            p for p in before.get("all_players", []) if p.get("player_id") not in ids
        ]
        played = [p for p in removed if p.get("is_dnp") is not True]
        by_id = {p["player_id"]: p for p in players}
        explicit_dnp = []
        for prior in before.get("all_players", []):
            current = by_id.get(prior.get("player_id"))
            if (
                current is None
                or prior.get("is_dnp") is True
                or current.get("is_dnp") is not True
            ):
                continue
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
            if (
                _seconds(prior) is None
                or _seconds(current) != 0
                or str(prior.get("player_name", "")).casefold()
                != str(current.get("player_name", "")).casefold()
                or any(
                    prior.get(k) not in (None, 0) or current.get(k) not in (None, 0)
                    for k in counters
                )
            ):
                return []
            # Identity remains explicitly present as DNP in two full official
            # FINALs; old minutes/derived +/- are kept in correction evidence.
            explicit_dnp.append(prior)
        if not played and not explicit_dnp:
            continue
        prior_seconds = _team_seconds(before.get("all_players", []))
        if played and (prior_seconds is None or prior_seconds <= expected + 2):
            return []
        # A missing scorer needs independent reconciliation, not this narrow rule.
        if any(p.get("pts") != 0 or not _seconds(p) for p in played):
            return []
        changes.extend(
            {"side": side, "player_id": p["player_id"], "previous_row": dict(p)}
            for p in played + explicit_dnp
        )
    return changes
