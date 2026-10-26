"""Publication decisions have no SQL, HTTP or source-adapter dependencies."""

from typing import Any

from bot.domain.boxscore_identity import previous_boxscore_fields
from bot.schemas.sync import SnapshotInput, StoredSnapshot


def observed_fields(value, path="value") -> frozenset[str]:
    """Presence includes entity identity, so a truncated roster cannot replace a fuller one."""
    fields = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("fetched_at", "is_stale", "snapshot_id", "game_clock"):
                continue
            fields.update(observed_fields(item, path + "." + key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            identity = next((item[k] for k in ("player_id", "game_id", "team_id")
                if isinstance(item, dict) and k in item), index)
            fields.update(observed_fields(item, f"{path}[{identity}]"))
    elif value is not None:
        fields.add(path)
    return frozenset(fields)


def publication_fields(kind: str, payload: dict[str, Any], fields: frozenset[str]) -> frozenset[str]:
    """Compare source facts, excluding presentation and scheduled zero placeholders."""
    import re
    if kind == "get_current_season_stats":
        return frozenset(fields - {"value.ts_pct", "value.game_score"})
    if kind == "get_scoreboard":
        optional = (".arena", ".start_time_msk", ".display_date_msk", ".series_note")
        scheduled = {g["game_id"] for g in payload.get("value", {}).get("games", [])
                     if g.get("status") == "scheduled" and
                     not any(g.get("home_periods", []) + g.get("away_periods", []))}
        return frozenset(f for f in fields if not f.endswith(optional) and not any(
            re.match(r"value\.games\[" + gid + r"\]\.(home|away)_periods\[", f)
            for gid in scheduled))
    if kind == "get_team_stats":
        value = payload.get("value", {})
        if isinstance(value, dict) and value.get("is_preseason_empty") is True:
            metrics = {"pace", "ortg", "drtg", "net_rating", "pace_rank", "ortg_rank",
                       "drtg_rank", "pts_per_game", "opp_pts_per_game"}
            # Legacy zero placeholders from a season without games are not observations.
            placeholders = {"value." + key for key in metrics if value.get(key) in (None, 0)}
            return frozenset(fields - placeholders)
    if kind == "get_game_box_score":
        # NBA.com may remove a listed non-participant during a game. Such a
        # row has no observed playing statistics to lose; played rows remain guarded.
        value = payload.get("value", {})
        nonparticipants = set()
        for side in ("home_team", "away_team"):
            for player in value.get(side, {}).get("all_players", []):
                if (player.get("is_dnp") is True and player.get("minutes") == "DNP"
                        and all(player.get(k) in (None, 0) for k in
                            ("pts", "reb", "ast", "stl", "blk", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "plus_minus", "fg_pct"))):
                    nonparticipants.add(f"value.{side}.all_players[{player['player_id']}].")
        return frozenset(f for f in fields if ".starters[" not in f and ".bench[" not in f
            and not any(f.startswith(prefix) for prefix in nonparticipants))
    return fields


def retain_scoreboard_start_times(observation, previous):
    """Retain an attested schedule field without hiding lost sporting facts."""
    if previous is None or observation.kind != 'get_scoreboard':
        return observation
    import copy
    payload = copy.deepcopy(observation.payload)
    current = payload.get('value', {})
    old = previous.payload.get('value', {})
    if current.get('date_str') != old.get('date_str'):
        return observation
    old_games = {g['game_id']: g for g in old.get('games', [])}
    retained = dict(payload.get('retained_fields', {}))
    for game in current.get('games', []):
        prior = old_games.get(game['game_id'])
        if prior is None or any(game.get(k) != prior.get(k) for k in ('home_team_id', 'away_team_id')):
            continue
        for field in ('start_time_utc','start_time_msk','display_date_msk'):
            if field!='start_time_utc' and game.get('start_time_utc')!=prior.get('start_time_utc'):
                continue
            if game.get(field) is None and prior.get(field) is not None:
                game[field] = prior[field]
                key = f"value.games[{game['game_id']}].{field}"
                retained[key] = previous.payload.get('retained_fields', {}).get(key, {
                    'snapshot_id': previous.snapshot_id,
                    'source_sha256': previous.content_sha256,
                    'fetched_at': previous.fetched_at.isoformat(),
                })
    if retained:
        payload['retained_fields'] = retained
        return observation.model_copy(update={'payload': payload, 'known_fields': observed_fields(current)})
    return observation


def rejection_reason(observation: SnapshotInput, previous: StoredSnapshot | None, *, blocked: bool = False,
                     final_confirmation: StoredSnapshot | None = None) -> str | None:
    reason = None
    if blocked or observation.verification_status == "disputed":
        reason = "source_disputed"
    elif previous is not None:
        if (observation.kind == "get_career_stats" and
                observation.payload.get("value", {}).get("gp_total", 0) == 0 and
                previous.payload.get("value", {}).get("gp_total", 0) > 0):
            return "career_games_regression"
        rank = {"unknown": 0, "partial": 1, "complete": 2}
        phase = {None: 0, "scheduled": 1, "live": 2, "final": 3}
        if observation.kind == 'get_scoreboard' and observation.payload['value']['date_str'] != previous.payload['value']['date_str']:
            reason = 'scoreboard_date_mismatch'
        elif observation.fetched_at <= previous.fetched_at:
            reason = "older_observation"
        elif phase[observation.game_status] < phase[previous.game_status]:
            reason = "game_status_regression"
        elif (rank[observation.coverage_status] < rank[previous.coverage_status]
              and not (observation.kind == "get_player_game_batch"
                       and observation.payload.get("batch_validation", {}).get("version") == 1)):
            reason = "less_complete_response"
        else:
            old_fields = previous_boxscore_fields(publication_fields(previous.kind, previous.payload, previous.known_fields), observation, previous)
            if observation.kind == "get_career_stats":
                old, new = (s.payload.get("value", {}) for s in (previous, observation))
                if (old.get("no_regular_season_games") is True and old.get("gp_total") == 0
                        and new.get("no_regular_season_games") is True and new.get("gp_total") == 0
                        and new.get("data_source") == "nba_official"
                        and new.get("no_games_evidence") in (
                            "empty_regular_career_and_official_identity",
                            "official_identity_and_available_seasons", "official_regular_career_gp_zero")
                        and observation.payload.get("responses")):
                    # Legacy zero averages on a career with no games are not
                    # measured sporting facts. Positive/missing evidence stays guarded.
                    placeholders = {"value." + key for key, value in old.items()
                        if (key.endswith("_total") or key.endswith("_per_game") or key.endswith("_pct"))
                        and key != "gp_total" and value == 0}
                    old_fields = frozenset(old_fields - placeholders)
            from bot.domain.final_roster_correction import final_roster_corrections
            corrections = final_roster_corrections(observation, previous, final_confirmation)
            prefixes = tuple(f"value.{c['side']}.all_players[{c['player_id']}]." for c in corrections)
            old_fields = frozenset(f for f in old_fields if not f.startswith(prefixes))
            if not publication_fields(observation.kind, observation.payload, observation.known_fields).issuperset(old_fields):
                reason = "lost_known_fields"
        if reason is None and observation.kind == "get_scoreboard":
            old_games = {g["game_id"]: g for g in previous.payload["value"]["games"]}
            for game in observation.payload["value"]["games"]:
                old = old_games.get(game["game_id"])
                if old and (phase[game["status"]] < phase[old["status"]] or
                            (game["home_team_id"], game["away_team_id"]) !=
                            (old["home_team_id"], old["away_team_id"])):
                    reason = "game_status_or_identity_regression"
    return reason
