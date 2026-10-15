"""Explicit source catalog for the durable worker; UI never imports this module."""
from bot.services.sync_validators import validate_box as validate_box, validate_standings_snapshot as validate_standings_snapshot, align_box_with_scoreboard as align_box_with_scoreboard, zero_game_reference as zero_game_reference
from datetime import datetime, timezone

from bot.schemas.sync import SnapshotInput
from bot.domain.publication import observed_fields as observed_fields
from bot.domain.operation_registry import build_operation_registry
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.schemas.operations import RESULT_TYPES, request_key, current_season, result_adapter
from bot.services.source_observation import TransportEvidence, transport_evidence
from bot.services.source_policy import SourceBackpressure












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
                rows = result_adapter("get_league_team_ratings").validate_python(parent.payload["value"])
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
                batch_validation = None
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
                        batch_validation = await validate_daily_games(value, session_factory)
                        daily_complete = batch_validation.complete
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
            from bot.services.source_publication import build_source_observation
            return await build_source_observation(operation, arguments, value, evidence,
                transport=transport, session_factory=session_factory, prefer_web=prefer_web,
                daily_complete=daily_complete, no_results_reference=no_results_reference,
                league_observations=league_observations, batch_validation=batch_validation)
        return fetch
    from bot.services.finance import fetch_financial_ledger
    entries = [(name, handler(name)) for name in RESULT_TYPES if name != "get_financial_ledger"]
    entries.append(("get_financial_ledger", fetch_financial_ledger))
    return build_operation_registry(entries, required=set(RESULT_TYPES))
