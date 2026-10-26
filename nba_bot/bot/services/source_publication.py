"""Validate and construct source observations separately from transport attempts."""

import logging
import re
from datetime import datetime, timedelta
from typing import Any, Literal

from pydantic import TypeAdapter

from bot.database.repositories.sync import SyncRepository
from bot.domain.publication import observed_fields
from bot.schemas.batch_validation import BatchValidationReport
from bot.schemas.operations import current_season, request_key, result_adapter
from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.source_observation import TransportEvidence
from bot.services.sync_validators import (
    SessionFactory,
    align_box_with_scoreboard,
    validate_box,
    validate_standings_snapshot,
)


async def build_source_observation(
    operation: str,
    arguments: dict[str, Any],
    value: Any,
    evidence: TransportEvidence,
    *,
    transport: object,
    session_factory: SessionFactory | None,
    prefer_web: bool,
    daily_complete: bool,
    no_results_reference: dict[str, Any] | None,
    league_observations: dict[str, SnapshotInput],
    batch_validation: BatchValidationReport | None = None,
) -> SnapshotInput:
    base_operation = operation.removesuffix("_fallback")
    if not evidence.responses or getattr(value, "is_stale", False):
        raise StatsServiceUnavailableError(
            "Источник не дал нового подтверждённого ответа."
        )
    adapter: TypeAdapter[Any] = result_adapter(base_operation)
    value = adapter.validate_python(value)
    if hasattr(value, "latest_team_id"):
        # Endpoint row order alone cannot prove end-of-season membership.
        value = value.model_copy(update={"latest_team_id": None})
    elif base_operation == "get_seasons_list":
        value = [row.model_copy(update={"latest_team_id": None}) for row in value]
    coverage: Literal["unknown", "partial", "complete"] = "partial"
    phase = None
    phase_reference = None
    ttl = 86400
    if base_operation == "get_game_box_score":
        if value.game_id != arguments["game_id"]:
            raise ValueError("boxscore game mismatch")
        if session_factory is not None:
            value, phase_reference = await align_box_with_scoreboard(
                value,
                session_factory,
                source_date_verified=any(
                    r["source"] in ("nba_cdn_boxscore", "nba_web_boxscore")
                    for r in evidence.responses
                ),
                independent_phase=prefer_web,
                require_phase_reference=isinstance(
                    getattr(transport, "live_source_mode", None), str
                ),
            )
        validate_box(value)
        if (
            prefer_web
            and value.status in ("live", "final")
            and any(
                not team.all_players
                or sum(p.pts for p in team.all_players) != team.total_score
                for team in (value.home_team, value.away_team)
            )
        ):
            from bot.services.nba_web_boxscore import UnsynchronizedBoxScoreError

            # Only numeric public game fields; never raw response/URL/headers.
            for team in (value.home_team, value.away_team):
                points = sum(p.pts for p in team.all_players)
                if not team.all_players or points != team.total_score:
                    logging.getLogger(__name__).warning(
                        "[BOXSCORE CONSISTENCY] game=%s team=%s phase=%s players=%s team_points=%s player_points=%s",
                        value.game_id,
                        team.team_id,
                        value.status,
                        len(team.all_players),
                        team.total_score,
                        points,
                    )
            raise UnsynchronizedBoxScoreError(
                "NBA page team score and player totals disagree"
            )
        phase = value.status
        from bot.services.live_policy import configured_live_policy

        ttl = (
            configured_live_policy().boxscore_seconds
            if phase == "live"
            else 180
            if phase == "scheduled"
            else 86400
        )
        if phase != "scheduled" and all(
            t.all_players and sum(p.pts for p in t.all_players) == t.total_score
            for t in (value.home_team, value.away_team)
        ):
            coverage = "complete"
    elif base_operation == "get_scoreboard":
        if value.date_str != arguments["game_date"]:
            raise ValueError("scoreboard date mismatch")
        # Membership completeness is independent of player statistics completeness.
        schedule_source = evidence.responses[-1]["source"]
        if schedule_source in ("nba_stats:scoreboardv3", "nba_cdn_scoreboard"):
            coverage = "complete"
        elif value.games and schedule_source == "nba_stats":
            coverage = "complete"
        from bot.services.live_daemon import LiveDaemon

        ttl = LiveDaemon().get_poll_interval(LiveDaemon().compute_next_state(value))
    elif base_operation == "get_team_metadata":
        if (
            value.team_id != arguments["team_id"]
            or arguments["season"] != current_season()
        ):
            raise ValueError("current team metadata identity or season mismatch")
        coverage = "complete"
        ttl = 30 * 86400
    elif base_operation.startswith("get_player") or base_operation in (
        "get_current_season_stats",
        "get_advanced_stats",
        "get_career_stats",
        "get_game_log",
    ):
        if (
            base_operation == "get_player_bio"
            and value.player_id != arguments["player_id"]
        ):
            raise ValueError("player identity mismatch")
        if base_operation in ("get_current_season_stats", "get_advanced_stats") and (
            value is None or value.season != current_season()
        ):
            raise ValueError("current season mismatch")
    if base_operation == "get_season_detail" and value.season != arguments["season_id"]:
        raise ValueError("historical season mismatch")
    if base_operation == "get_team_roster":
        if value.team_id != arguments["team_id"] or value.season != (
            arguments.get("season") or current_season()
        ):
            raise ValueError("roster identity or season mismatch")
        if not value.data_available or not value.players:
            raise StatsServiceUnavailableError("Источник не подтвердил состав.")
        ids = [p.player_id for p in value.players]
        if len(ids) != len(set(ids)) or any(pid <= 0 for pid in ids):
            raise ValueError("invalid roster player identities")
        if any(
            not p.full_name.strip() or p.full_name == "Unknown" for p in value.players
        ):
            raise ValueError("unconfirmed roster player names")
        # Complete named endpoint response on this observation date; this is
        # not independent certification of all historical participation.
        coverage = "complete"
    if base_operation == "get_standings":
        validate_standings_snapshot(value, arguments.get("season") or current_season())
        from bot.services.standings_refresh import STANDINGS_REFRESH_SECONDS
        ttl = STANDINGS_REFRESH_SECONDS
        coverage = "complete"
    if base_operation == "get_league_leaders":
        if value.season != arguments["season"]:
            raise ValueError("leaders season mismatch")
        ttl = 64800
        coverage = "complete"
    if base_operation in ("get_active_player_stats", "get_active_player_advanced"):
        if arguments["season"] != current_season() or any(
            row.season != arguments["season"] for row in value.values()
        ):
            raise ValueError("active verification season mismatch")
        coverage = "complete"
        ttl = 64800
    if base_operation in ("get_player_game_batch", "get_league_team_ratings"):
        # Window membership may change after late official corrections.
        ttl = 64800
        coverage = (
            "complete"
            if base_operation == "get_league_team_ratings" or daily_complete
            else "partial"
        )
    if base_operation == "get_team_stats" and value.team_id != arguments["team_id"]:
        raise ValueError("team statistics identity mismatch")
    if base_operation == "get_game_log":
        ids = [row.game_id for row in value]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate game log identities")
        if any(
            row.season_type != arguments.get("season_type", "Regular Season")
            for row in value
        ):
            raise ValueError("game log competition mismatch")
    fetched = min(datetime.fromisoformat(r["fetched_at"]) for r in evidence.responses)
    body = adapter.dump_python(value, mode="json")
    box_observation = {}
    if base_operation == "get_game_box_score":
        # Receipt time is not proof that sporting facts changed.
        previous = None
        if session_factory is not None:
            async with session_factory() as session:
                previous = await SyncRepository(session).latest(
                    request_key(base_operation, arguments)
                )

        def sporting_value(raw: dict[str, Any]) -> dict[str, Any]:
            return {
                k: v
                for k, v in raw.items()
                if k not in ("fetched_at", "is_stale", "snapshot_id")
            }

        unchanged = previous is not None and sporting_value(
            previous.payload["value"]
        ) == sporting_value(body)
        observed_at = (
            previous.payload.get(
                "statistics_observed_at", previous.fetched_at.isoformat()
            )
            if previous is not None and unchanged
            else fetched.isoformat()
        )
        box_observation = {
            "statistics_observed_at": observed_at,
            "statistics_unchanged": unchanged,
        }
    if base_operation in (
        "get_career_stats",
        "get_player_bio",
        "get_team_roster",
        "get_team_metadata",
    ):
        from bot.services.refresh_policy import refresh_policy

        ttl = refresh_policy(base_operation).interval_seconds
        if base_operation == "get_career_stats":
            coverage = "complete"
    fields = observed_fields(body)
    if base_operation == "get_league_leaders":
        # Membership of a ranking changes legitimately between publications.
        fields = frozenset({"value.season", "value.qualification", "value.categories"})
    if base_operation in (
        "get_active_player_stats",
        "get_active_player_advanced",
        "get_player_game_batch",
    ):
        fields = frozenset({"value"})
    if base_operation == "get_team_roster":
        # Daily roster membership changes are legitimate. Compare available
        # columns, rather than requiring yesterday's removed players to remain.
        fields = frozenset(re.sub(r"\.players\[\d+\]", ".players[]", f) for f in fields)
    result = SnapshotInput(
        data_key=request_key(base_operation, arguments),
        kind=base_operation,
        payload={
            "value": body,
            "responses": evidence.responses,
            "phase_reference": phase_reference,
            "no_results_reference": no_results_reference,
            **box_observation,
            **({"batch_validation": batch_validation.model_dump(mode="json")}
               if batch_validation is not None else {}),
        },
        source="nba:upstream",
        source_version="stats-web-v3"
        if any(r["source"] == "nba_web_boxscore" for r in evidence.responses)
        else "stats-only-v2"
        if getattr(transport, "live_source_mode", None) == "stats_only"
        else "stats-cdn-v1",
        source_family="nba",
        fetched_at=fetched,
        fresh_until=fetched + timedelta(seconds=ttl),
        coverage_status=coverage,
        verification_status="source_matched",
        game_status=phase,
        known_fields=fields,
    )
    if base_operation == "get_league_team_ratings":
        league_observations[arguments["season"]] = result
    return result
