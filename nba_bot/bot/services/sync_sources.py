"""Explicit source catalog for the durable worker; UI never imports this module."""
from bot.security.validation import job_arguments
from datetime import datetime, timedelta, timezone
import re
import json

from pydantic import TypeAdapter

from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.local_stats_provider import RESULT_TYPES, request_key, current_season
from bot.services.source_observation import TransportEvidence, transport_evidence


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


def validate_box(box):
    if box.status not in ("scheduled", "live", "final"):
        raise ValueError("invalid game phase")
    if box.home_team.team_id == box.away_team.team_id:
        raise ValueError("duplicate game teams")
    for team in (box.home_team, box.away_team):
        if team.game_id != box.game_id or team.total_score < 0:
            raise ValueError("invalid team identity or score")
        ids = [p.player_id for p in team.all_players]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate boxscore players")
        if any(p.pts < 0 or p.reb < 0 or p.ast < 0 for p in team.all_players):
            raise ValueError("negative player statistics")
        # In-progress quarter totals may lag; only reject impossible excess.
        if sum(team.periods) + sum(team.ot) > team.total_score:
            raise ValueError("quarter totals exceed game score")
        if box.status == "final" and team.periods and sum(team.periods) + sum(team.ot) != team.total_score:
            raise ValueError("inconsistent final quarter totals")


async def align_box_with_scoreboard(value, session_factory):
    """Traditional box endpoints may omit phase/date; a matched saved board attests them."""
    from sqlalchemy import func, select, true
    from bot.database.models import DataSnapshot
    from bot.database.repositories.sync import unblocked
    games = func.json_each(DataSnapshot.payload, "$.value.games").table_valued("value").alias("game")
    async with session_factory() as session:
        row = (await session.execute(select(DataSnapshot, games.c.value.label("matched_game"))
            .join(games, true()).where(DataSnapshot.kind == "get_scoreboard",
                DataSnapshot.accepted.is_(True), unblocked(),
                func.json_extract(games.c.value, "$.game_id") == value.game_id)
            .order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(1))).first()
    if row is None:
        return value, None
    stored, raw_game = row
    game = json.loads(raw_game)
    if (game["home_team_id"], game["away_team_id"]) != (value.home_team.team_id, value.away_team.team_id):
        raise ValueError("boxscore teams conflict with matched scoreboard")
    updates = {"game_date": stored.payload["value"]["date_str"]}
    if game["status"] == "final":
        updates["status"] = "final"
    for side in ("home", "away"):
        team = getattr(value, side + "_team")
        if not team.periods and game.get(side + "_score") == team.total_score:
            updates[side + "_team"] = team.model_copy(update={
                "periods": game.get(side + "_periods", []), "ot": game.get(side + "_ot", [])})
    proof = {"snapshot_id":stored.id, "sha256":stored.content_sha256,
             "fetched_at":stored.fetched_at.replace(tzinfo=timezone.utc).isoformat()}
    return value.model_copy(update=updates), proof


def source_handlers(transport, *, session_factory=None):
    transport.persist_legacy = False  # Publication happens only after DTO/key/source validation.
    def handler(operation):
        async def fetch(arguments):
            arguments = job_arguments(operation, arguments)
            # One worker owns this transport; bypass its process cache for a real refresh.
            await transport.cache.invalidate_prefix("stats:")
            evidence = TransportEvidence()
            token = transport_evidence.set(evidence)
            try:
                args = dict(arguments)
                if operation == "get_league_team_ratings":
                    args["force_refresh"] = True
                value = None
                if operation == "get_scoreboard" and hasattr(transport, "fetch_scoreboard_cdn"):
                    value = await transport.fetch_scoreboard_cdn(args["game_date"])
                if value is None:
                    value = await getattr(transport, operation)(**args)
            finally:
                transport_evidence.reset(token)
            if not evidence.responses or getattr(value, "is_stale", False):
                raise StatsServiceUnavailableError("Источник не дал нового подтверждённого ответа.")
            adapter = TypeAdapter(RESULT_TYPES[operation])
            value = adapter.validate_python(value)
            if hasattr(value, "latest_team_id"):
                # Endpoint row order alone cannot prove end-of-season membership.
                value = value.model_copy(update={"latest_team_id": None})
            elif operation == "get_seasons_list":
                value = [row.model_copy(update={"latest_team_id": None}) for row in value]
            coverage = "partial"
            phase = None
            phase_reference = None
            ttl = 86400
            if operation == "get_game_box_score":
                if value.game_id != arguments["game_id"]:
                    raise ValueError("boxscore game mismatch")
                if session_factory is not None:
                    value, phase_reference = await align_box_with_scoreboard(value, session_factory)
                validate_box(value)
                phase = value.status
                ttl = 30 if phase == "live" else 300 if phase == "scheduled" else 86400
                if all(t.all_players and sum(p.pts for p in t.all_players) == t.total_score
                       for t in (value.home_team, value.away_team)):
                    coverage = "complete"
            elif operation == "get_scoreboard":
                if value.date_str != arguments["game_date"]:
                    raise ValueError("scoreboard date mismatch")
                ttl = 60 if any(g.status.value == "live" for g in value.games) else 300
            elif operation.startswith("get_player") or operation in (
                    "get_current_season_stats", "get_advanced_stats", "get_career_stats", "get_game_log"):
                if operation == "get_player_bio" and value.player_id != arguments["player_id"]:
                    raise ValueError("player identity mismatch")
                if operation == "get_current_season_stats" and value.season != current_season():
                    raise ValueError("current season mismatch")
            if operation == "get_season_detail" and value.season != arguments["season_id"]:
                raise ValueError("historical season mismatch")
            if operation == "get_team_roster":
                if value.team_id != arguments["team_id"] or value.season != (arguments.get("season") or current_season()):
                    raise ValueError("roster identity or season mismatch")
                if not value.data_available or not value.players:
                    raise StatsServiceUnavailableError("Источник не подтвердил состав.")
                ids = [p.player_id for p in value.players]
                if len(ids) != len(set(ids)) or any(pid <= 0 for pid in ids):
                    raise ValueError("invalid roster player identities")
                if any(not p.full_name.strip() or p.full_name == "Unknown" for p in value.players):
                    raise ValueError("unconfirmed roster player names")
                # Complete named endpoint response on this observation date; this is
                # not independent certification of all historical participation.
                coverage = "complete"
            if operation == "get_standings":
                if value.season != (arguments.get("season") or current_season()):
                    raise ValueError("standings season mismatch")
                if not (value.east or value.west):
                    raise StatsServiceUnavailableError("Источник не подтвердил таблицу.")
            if operation == "get_team_stats" and value.team_id != arguments["team_id"]:
                raise ValueError("team statistics identity mismatch")
            if operation == "get_game_log":
                ids = [row.game_id for row in value]
                if len(ids) != len(set(ids)):
                    raise ValueError("duplicate game log identities")
                if any(row.season_type != arguments.get("season_type", "Regular Season") for row in value):
                    raise ValueError("game log competition mismatch")
            fetched = min(datetime.fromisoformat(r["fetched_at"]) for r in evidence.responses)
            body = adapter.dump_python(value, mode="json")
            fields = observed_fields(body)
            if operation == "get_team_roster":
                # Daily roster membership changes are legitimate. Compare available
                # columns, rather than requiring yesterday's removed players to remain.
                fields = frozenset(re.sub(r"\.players\[\d+\]", ".players[]", f) for f in fields)
            return SnapshotInput(data_key=request_key(operation, arguments), kind=operation,
                payload={"value": body, "responses": evidence.responses, "phase_reference": phase_reference},
                source="nba:upstream", source_version="stats-cdn-v1", source_family="nba",
                fetched_at=fetched, fresh_until=fetched + timedelta(seconds=ttl),
                coverage_status=coverage, verification_status="source_matched",
                game_status=phase, known_fields=fields)
        return fetch
    return {name: handler(name) for name in RESULT_TYPES}
