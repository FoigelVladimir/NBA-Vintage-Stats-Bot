"""Explicit source catalog for the durable worker; UI never imports this module."""
from datetime import datetime, timedelta, timezone
import re
import json

from pydantic import TypeAdapter

from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.local_stats_provider import RESULT_TYPES, request_key, current_season
from bot.services.source_observation import TransportEvidence, transport_evidence
from bot.services.source_policy import SourceBackpressure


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
    if box.status in ("live", "final") and not (
        box.home_team.all_players or box.away_team.all_players
    ):
        from bot.services.raw_boxscore import IncompleteBoxScoreError
        raise IncompleteBoxScoreError("Player statistics are unavailable for a started game")
    identities = [p.player_id for t in (box.home_team, box.away_team) for p in t.all_players]
    if len(identities) != len(set(identities)) or any(pid <= 0 for pid in identities):
        raise ValueError("invalid game player identities")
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


def validate_standings_snapshot(value, season):
    if value is None or value.season != season:
        raise ValueError("standings season mismatch")
    teams = value.east + value.west
    if len(value.east) != 15 or len(value.west) != 15 or value.unclassified:
        raise ValueError("standings require 15 confirmed teams per conference")
    if len({t.team_id for t in teams}) != 30 or any(t.team_id <= 0 for t in teams):
        raise ValueError("standings identities must be unique")
    if {t.team_id for t in teams} != set(range(1610612737, 1610612767)):
        raise ValueError("standings contain unknown current NBA teams")
    for conference, rows in (("east", value.east), ("west", value.west)):
        if any(t.conference.lower() != conference for t in rows):
            raise ValueError("standings conference mismatch")
        if any(t.wins is None or t.losses is None or min(t.wins, t.losses) < 0
               or t.wins + t.losses > 82 for t in rows):
            raise ValueError("invalid standings record")
        if {t.rank for t in rows} != set(range(1, 16)):
            raise ValueError("invalid conference ranks")
        leader = next(t for t in rows if t.rank == 1)
        for t in rows:
            games = t.wins + t.losses
            if t.win_pct is None or not 0 <= t.win_pct <= 1:
                raise ValueError("invalid standings percentage")
            if games and abs(t.win_pct - t.wins / games) > .001:
                raise ValueError("standings percentage conflicts with record")
            if t.games_back != "-" and float(t.games_back) < 0:
                raise ValueError("invalid games back")
            expected_gb = ((leader.wins - t.wins) + (t.losses - leader.losses)) / 2
            actual_gb = 0 if t.games_back == "-" else float(t.games_back)
            if abs(actual_gb - expected_gb) > .01:
                raise ValueError("games back conflicts with record")
    if sum(t.wins for t in teams) != sum(t.losses for t in teams):
        raise ValueError("standings wins and losses unbalanced")


async def align_box_with_scoreboard(value, session_factory, *, source_date_verified=False,
                                    require_phase_reference=True, independent_phase=False):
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
        if require_phase_reference and not source_date_verified:
            raise ValueError("Stats boxscore requires a matching accepted scoreboard")
        return value, None
    stored, raw_game = row
    game = json.loads(raw_game)
    if (game["home_team_id"], game["away_team_id"]) != (value.home_team.team_id, value.away_team.team_id):
        raise ValueError("boxscore teams conflict with matched scoreboard")
    if source_date_verified and value.game_date != stored.payload["value"]["date_str"]:
        raise ValueError("CDN game date conflicts with matched scoreboard")
    if independent_phase:
        # The dated NBA.com game page attests its own phase. An older daily
        # board cannot gate LIVE or FINAL, but a confirmed FINAL cannot regress.
        if game["status"] == "final" and value.status != "final":
            raise ValueError("NBA page would regress a confirmed final game")
        return value, {"snapshot_id": stored.id, "sha256": stored.content_sha256,
            "game_id": value.game_id, "game_date": value.game_date,
            "status": game["status"], "phase_source": "nba_web_boxscore",
            "fetched_at": stored.fetched_at.replace(tzinfo=timezone.utc).isoformat()}
    updates = {"game_date": stored.payload["value"]["date_str"], "status": game["status"]}
    if (datetime.now(timezone.utc) - stored.fetched_at.replace(tzinfo=timezone.utc)).total_seconds() > 180 \
            and game["status"] != "final":
        from bot.database.repositories.sync import SyncRepository
        async with session_factory() as session:
            day = stored.payload["value"]["date_str"]
            await SyncRepository(session).enqueue(request_key("get_scoreboard", {"game_date": day}),
                "get_scoreboard", {"game_date": day}, priority=100,
                retry_failed=True, respect_retry_at=True)
        from bot.services.raw_boxscore import BoxScoreReferencePendingError
        raise BoxScoreReferencePendingError("boxscore phase reference is stale")
    if source_date_verified and value.status != game["status"]:
        from bot.database.repositories.sync import SyncRepository
        from bot.services.raw_boxscore import BoxScoreReferencePendingError
        async with session_factory() as session:
            day = stored.payload["value"]["date_str"]
            await SyncRepository(session).enqueue(request_key("get_scoreboard", {"game_date":day}),
                "get_scoreboard", {"game_date":day}, priority=100,
                retry_failed=True, respect_retry_at=True)
        raise BoxScoreReferencePendingError("source phase conflicts with matched scoreboard")
    for side in ("home", "away"):
        team = getattr(value, side + "_team")
        if not team.periods and game.get(side + "_score") == team.total_score:
            updates[side + "_team"] = team.model_copy(update={
                "periods": game.get(side + "_periods", []), "ot": game.get(side + "_ot", [])})
    proof = {"snapshot_id":stored.id, "sha256":stored.content_sha256, "status": game["status"],
             "game_id": value.game_id, "game_date": updates["game_date"],
             "fetched_at":stored.fetched_at.replace(tzinfo=timezone.utc).isoformat()}
    return value.model_copy(update=updates), proof


async def zero_game_reference(session_factory, season):
    """A fresh accepted 30-team standings response proves no regular games yet."""
    if session_factory is None or season != current_season():
        return None, ()
    from bot.database.repositories.sync import SyncRepository
    async with session_factory() as session:
        stored = await SyncRepository(session).latest(request_key("get_standings", {"season": season}))
    if stored is None or stored.coverage_status != "complete" or not stored.fresh_until or stored.fresh_until <= datetime.now(timezone.utc):
        return None, ()
    board = TypeAdapter(RESULT_TYPES["get_standings"]).validate_python(stored.payload["value"])
    if board is None:
        return None, ()
    validate_standings_snapshot(board, season)
    rows = board.east + board.west
    return (stored, rows) if all(row.wins == 0 and row.losses == 0 for row in rows) else (None, ())


def source_handlers(transport, *, session_factory=None):
    transport.persist_legacy = False  # Publication happens only after DTO/key/source validation.
    league_observations = {}
    def handler(operation):
        async def fetch(arguments):
            from bot.database.repositories.sync import SyncRepository
            base_operation = operation.removesuffix("_fallback")
            prefer_web = (base_operation == "get_game_box_score"
                and callable(getattr(transport, "_fetch_nba_web_box_score", None)))

            async def fetch_web_box():
                from bot.database.repositories.sync import SyncRepository
                paused = None
                if session_factory is not None:
                    async with session_factory() as session:
                        paused = await SyncRepository(session).latest("source-pause:nba_web")
                if paused is not None:
                    until = datetime.fromisoformat(paused.payload["until"])
                    if until > datetime.now(timezone.utc):
                        import math
                        raise SourceBackpressure(paused.payload["status"],
                            math.ceil((until-datetime.now(timezone.utc)).total_seconds()),
                            attempted=False, origin="nba_web")
                return await transport._fetch_nba_web_box_score(arguments["game_id"])
            if not prefer_web and session_factory is not None and (getattr(transport, "live_source_mode", None) == "stats_only"
                    or base_operation not in ("get_scoreboard", "get_game_box_score") or operation.endswith("_fallback")):
                from bot.database.repositories.sync import SyncRepository
                async with session_factory() as session:
                    pause = await SyncRepository(session).latest("source-pause:nba_stats")
                if pause:
                    remaining = (datetime.fromisoformat(pause.payload["until"]) - datetime.now(timezone.utc)).total_seconds()
                    if remaining > 0:
                        import math
                        raise SourceBackpressure(pause.payload["status"], math.ceil(remaining), attempted=False)
            if base_operation == "get_league_leaders":
                reference, rows = await zero_game_reference(session_factory, arguments["season"])
                if reference is not None:
                    from bot.schemas.leaders import LeagueLeadersDTO
                    from bot.services.league_leaders import CATEGORIES
                    body = LeagueLeadersDTO(season=arguments["season"],
                        categories={category: [] for category in CATEGORIES}).model_dump(mode="json")
                    return SnapshotInput(data_key=request_key(base_operation, arguments), kind=base_operation,
                        payload={"value": body, "responses": reference.payload.get("responses", []),
                            "no_results_reference": {"snapshot_id": reference.snapshot_id, "sha256": reference.content_sha256}},
                        source=reference.source, source_version=reference.source_version, source_family=reference.source_family,
                        fetched_at=reference.fetched_at, fresh_until=reference.fresh_until,
                        coverage_status="complete", verification_status=reference.verification_status,
                        known_fields=frozenset({"value.season", "value.qualification", "value.categories"}))
            if base_operation == "get_team_stats" and arguments.get("season") == current_season():
                parent_args = {"season": arguments["season"], "force_refresh": False}
                parent = league_observations.get(arguments["season"])
                if session_factory is not None:
                    async with session_factory() as session:
                        stored = await SyncRepository(session).latest(request_key("get_league_team_ratings", parent_args))
                    if stored is not None and (parent is None or stored.fetched_at >= parent.fetched_at):
                        parent = SnapshotInput(data_key=stored.data_key, kind=stored.kind,
                            payload=stored.payload, source=stored.source, source_version=stored.source_version,
                            source_family=stored.source_family, fetched_at=stored.fetched_at,
                            fresh_until=stored.fresh_until, coverage_status=stored.coverage_status,
                            verification_status=stored.verification_status, known_fields=stored.known_fields)
                if parent is None or not parent.fresh_until or parent.fresh_until <= datetime.now(timezone.utc):
                    parent = await handler("get_league_team_ratings")(parent_args)
                rows = TypeAdapter(RESULT_TYPES["get_league_team_ratings"]).validate_python(parent.payload["value"])
                team = next((row for row in rows if row.team_id == arguments["team_id"]), None)
                if team is None:
                    raise ValueError("team absent from accepted league batch")
                body = team.model_dump(mode="json")
                return parent.model_copy(update={"data_key": request_key(base_operation, arguments),
                    "kind": base_operation, "payload": {"value": body,
                        "responses": parent.payload.get("responses", []),
                        "derived_from": {"data_key": parent.data_key, "fetched_at": parent.fetched_at.isoformat()},
                        "no_results_reference": parent.payload.get("no_results_reference")},
                    "known_fields": observed_fields(body)})
            # Bypass only the requested slice; live refreshes preserve other players' caches.
            if "player_id" in arguments:
                await transport.cache.invalidate_prefix(f"stats:{arguments['player_id']}:")
            elif base_operation == "get_scoreboard":
                await transport.cache.delete(f"stats:scoreboard:{arguments['game_date']}")
            elif base_operation == "get_game_box_score":
                await transport.cache.delete(f"stats:game:{arguments['game_id']}:boxscore")
            elif "team_id" in arguments:
                await transport.cache.invalidate_prefix(f"stats:team:{arguments['team_id']}:")
            elif base_operation == "get_standings":
                await transport.cache.invalidate_prefix("stats:standings:")
            elif base_operation == "get_league_team_ratings":
                await transport.cache.invalidate_prefix("stats:league_team_ratings:")
            evidence = TransportEvidence()
            token = transport_evidence.set(evidence)
            try:
                args = dict(arguments)
                if operation == "get_league_team_ratings":
                    args["force_refresh"] = True
                value = await fetch_web_box() if prefer_web else None
                daily_complete = False
                no_results_reference = None
                cdn_lane = not prefer_web and getattr(transport, "live_source_mode", "cdn_primary") == "cdn_primary" and session_factory is not None and (
                    (operation == "get_scoreboard" and hasattr(transport, "fetch_scoreboard_cdn")) or
                    (operation == "get_game_box_score" and hasattr(transport, "_fetch_cdn_live_box_score")))
                pressure = None
                try:
                    if cdn_lane and callable(getattr(transport, "cdn_backpressure", None)):
                        candidate = transport.cdn_backpressure()
                        pressure = candidate if isinstance(candidate, SourceBackpressure) else None
                    if pressure is None:
                        if (not prefer_web and getattr(transport, "live_source_mode", "cdn_primary") == "cdn_primary"
                                and operation == "get_scoreboard" and hasattr(transport, "fetch_scoreboard_cdn")):
                            value = await transport.fetch_scoreboard_cdn(args["game_date"])
                        if operation == "get_game_box_score" and cdn_lane:
                            value = await transport._fetch_cdn_live_box_score(args["game_id"])
                except SourceBackpressure as exc:
                    pressure = exc
                if cdn_lane and value is None and pressure is None and callable(getattr(transport, "cdn_backpressure", None)):
                    candidate = transport.cdn_backpressure()
                    pressure = candidate if isinstance(candidate, SourceBackpressure) else None
                if cdn_lane and pressure is not None:
                    pressure.origin = "nba_cdn"
                if cdn_lane and value is None:
                    fallback = operation + "_fallback"
                    from bot.database.repositories.sync import SyncRepository
                    from bot.database.models import SyncJob
                    from sqlalchemy import select
                    async with session_factory() as session:
                        priority = await session.scalar(select(SyncJob.priority).where(
                            SyncJob.data_key == request_key(operation, arguments)))
                        await SyncRepository(session).enqueue(request_key(fallback, arguments), fallback,
                            arguments, priority=priority if priority is not None else 100,
                            retry_failed=True, respect_retry_at=True)
                    if pressure is not None:
                        raise pressure
                    raise StatsServiceUnavailableError("CDN не дал свежих данных; резервная загрузка в очереди.")
                if operation == "get_league_leaders":
                    from bot.services.league_leaders import LeagueLeadersService
                    value = await LeagueLeadersService(transport).get(args["season"])
                if operation == "get_career_stats":
                    from bot.services.active_career_source import fetch_active_career
                    value = await fetch_active_career(transport, args["player_id"])
                if operation == "get_active_player_stats":
                    from bot.services.active_player_batch import fetch_active_season_batch
                    value = await fetch_active_season_batch(transport, args["season"])
                if operation == "get_active_player_advanced":
                    from bot.services.active_advanced_batch import fetch_active_advanced_batch
                    value = await fetch_active_advanced_batch(transport, args["season"])
                if operation == "get_player_game_batch":
                    from bot.services.player_game_batch import fetch_player_game_batch
                    value = await fetch_player_game_batch(transport, **args)
                    if session_factory is not None:
                        from bot.services.player_batch_validation import validate_daily_games
                        daily_complete = await validate_daily_games(value, session_factory)
                if operation == "get_league_team_ratings":
                    from bot.services.team_stats_batch import fetch_team_season_batch
                    empty_teams = ()
                    standings, rows = await zero_game_reference(session_factory, args["season"])
                    if standings is not None:
                        from bot.schemas.team import TeamAdvancedStatsDTO
                        empty_teams = tuple(TeamAdvancedStatsDTO(team_id=row.team_id,
                            team_name=row.team_name, team_abbreviation=row.abbreviation,
                            season=args["season"], is_preseason_empty=True) for row in rows)
                        no_results_reference = {"snapshot_id": standings.snapshot_id,
                            "sha256": standings.content_sha256}
                    value = await fetch_team_season_batch(transport, args["season"], empty_teams=empty_teams)
                if operation == "get_team_metadata":
                    from bot.services.team_metadata_source import TeamMetadataSource
                    value = await TeamMetadataSource().fetch(transport, args["team_id"], args["season"])
                if value is None:
                    value = await getattr(transport, base_operation)(**args)
            finally:
                transport_evidence.reset(token)
            if not evidence.responses or getattr(value, "is_stale", False):
                raise StatsServiceUnavailableError("Источник не дал нового подтверждённого ответа.")
            adapter = TypeAdapter(RESULT_TYPES[base_operation])
            value = adapter.validate_python(value)
            if hasattr(value, "latest_team_id"):
                # Endpoint row order alone cannot prove end-of-season membership.
                value = value.model_copy(update={"latest_team_id": None})
            elif base_operation == "get_seasons_list":
                value = [row.model_copy(update={"latest_team_id": None}) for row in value]
            coverage = "partial"
            phase = None
            phase_reference = None
            ttl = 86400
            if base_operation == "get_game_box_score":
                if value.game_id != arguments["game_id"]:
                    raise ValueError("boxscore game mismatch")
                if session_factory is not None:
                    value, phase_reference = await align_box_with_scoreboard(value, session_factory,
                        source_date_verified=any(r["source"] in ("nba_cdn_boxscore", "nba_web_boxscore") for r in evidence.responses),
                        independent_phase=prefer_web,
                        require_phase_reference=isinstance(getattr(transport, "live_source_mode", None), str))
                validate_box(value)
                if prefer_web and value.status in ("live", "final") and any(
                    not team.all_players or sum(p.pts for p in team.all_players) != team.total_score
                    for team in (value.home_team, value.away_team)
                ):
                    from bot.services.nba_web_boxscore import UnsynchronizedBoxScoreError
                    raise UnsynchronizedBoxScoreError("NBA page team score and player totals disagree")
                phase = value.status
                from bot.services.live_policy import configured_live_policy
                ttl = configured_live_policy().boxscore_seconds if phase == "live" else 180 if phase == "scheduled" else 86400
                if phase != "scheduled" and all(t.all_players and sum(p.pts for p in t.all_players) == t.total_score
                       for t in (value.home_team, value.away_team)):
                    coverage = "complete"
            elif base_operation == "get_scoreboard":
                if value.date_str != arguments["game_date"]:
                    raise ValueError("scoreboard date mismatch")
                from bot.services.live_daemon import LiveDaemon
                ttl = LiveDaemon().get_poll_interval(LiveDaemon().compute_next_state(value))
            elif base_operation == "get_team_metadata":
                if value.team_id != arguments["team_id"] or arguments["season"] != current_season():
                    raise ValueError("current team metadata identity or season mismatch")
                coverage = "complete"
                ttl = 30 * 86400
            elif base_operation.startswith("get_player") or base_operation in (
                    "get_current_season_stats", "get_advanced_stats", "get_career_stats", "get_game_log"):
                if base_operation == "get_player_bio" and value.player_id != arguments["player_id"]:
                    raise ValueError("player identity mismatch")
                if base_operation in ("get_current_season_stats", "get_advanced_stats") and (value is None or value.season != current_season()):
                    raise ValueError("current season mismatch")
            if base_operation == "get_season_detail" and value.season != arguments["season_id"]:
                raise ValueError("historical season mismatch")
            if base_operation == "get_team_roster":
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
            if base_operation == "get_standings":
                validate_standings_snapshot(value, arguments.get("season") or current_season())
                ttl = 64800
                coverage = "complete"
            if base_operation == "get_league_leaders":
                if value.season != arguments["season"]:
                    raise ValueError("leaders season mismatch")
                ttl = 64800
                coverage = "complete"
            if base_operation in ("get_active_player_stats", "get_active_player_advanced"):
                if arguments["season"] != current_season() or any(
                    row.season != arguments["season"] for row in value.values()):
                    raise ValueError("active verification season mismatch")
                coverage = "complete"
                ttl = 64800
            if base_operation in ("get_player_game_batch", "get_league_team_ratings"):
                # Window membership may change after late official corrections.
                ttl = 64800
                coverage = "complete" if base_operation == "get_league_team_ratings" or daily_complete else "partial"
            if base_operation == "get_team_stats" and value.team_id != arguments["team_id"]:
                raise ValueError("team statistics identity mismatch")
            if base_operation == "get_game_log":
                ids = [row.game_id for row in value]
                if len(ids) != len(set(ids)):
                    raise ValueError("duplicate game log identities")
                if any(row.season_type != arguments.get("season_type", "Regular Season") for row in value):
                    raise ValueError("game log competition mismatch")
            fetched = min(datetime.fromisoformat(r["fetched_at"]) for r in evidence.responses)
            body = adapter.dump_python(value, mode="json")
            box_observation = {}
            if base_operation == "get_game_box_score":
                # Receipt time is not proof that sporting facts changed.
                previous = None
                if session_factory is not None:
                    async with session_factory() as session:
                        previous = await SyncRepository(session).latest(request_key(base_operation, arguments))
                def sporting_value(raw):
                    return {k: v for k, v in raw.items()
                        if k not in ("fetched_at", "is_stale", "snapshot_id")}
                unchanged = previous is not None and sporting_value(previous.payload["value"]) == sporting_value(body)
                observed_at = (previous.payload.get("statistics_observed_at", previous.fetched_at.isoformat())
                               if unchanged else fetched.isoformat())
                box_observation = {"statistics_observed_at": observed_at, "statistics_unchanged": unchanged}
            fields = observed_fields(body)
            if base_operation == "get_league_leaders":
                # Membership of a ranking changes legitimately between publications.
                fields = frozenset({"value.season", "value.qualification", "value.categories"})
            if base_operation in ("get_active_player_stats", "get_active_player_advanced", "get_player_game_batch"):
                fields = frozenset({"value"})
            if base_operation == "get_team_roster":
                # Daily roster membership changes are legitimate. Compare available
                # columns, rather than requiring yesterday's removed players to remain.
                fields = frozenset(re.sub(r"\.players\[\d+\]", ".players[]", f) for f in fields)
            result = SnapshotInput(data_key=request_key(base_operation, arguments), kind=base_operation,
                payload={"value": body, "responses": evidence.responses, "phase_reference": phase_reference, "no_results_reference": no_results_reference, **box_observation},
                source="nba:upstream", source_version="stats-web-v3" if any(r["source"] == "nba_web_boxscore" for r in evidence.responses) else "stats-only-v2" if getattr(transport, "live_source_mode", None) == "stats_only" else "stats-cdn-v1", source_family="nba",
                fetched_at=fetched, fresh_until=fetched + timedelta(seconds=ttl),
                coverage_status=coverage, verification_status="source_matched",
                game_status=phase, known_fields=fields)
            if base_operation == "get_league_team_ratings":
                league_observations[arguments["season"]] = result
            return result
        return fetch
    handlers = {name: handler(name) for name in RESULT_TYPES}
    from bot.services.finance import fetch_financial_ledger
    handlers["get_financial_ledger"] = fetch_financial_ledger
    return handlers
