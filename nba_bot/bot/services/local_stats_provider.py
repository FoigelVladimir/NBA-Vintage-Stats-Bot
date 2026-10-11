"""Local-only implementation of the screen contract. No network adapter is imported.

Missing/stale reads enqueue one durable job. Background transport is wired separately.
"""
from collections.abc import Callable
import asyncio
from datetime import datetime, timezone
import json
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter

from bot.database.models import Player, SyncJob
from bot.database.career_integrity import CAREER_FIELDS, clean_career_record
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.database.repositories.sync import SyncRepository
from bot.schemas.archive import (AllDefensiveTeamDTO, AllNBATeamDTO, AllRookieTeamDTO,
    AllStarGameSummaryDTO, SeasonDraftDTO, SeasonPlayoffsSummaryDTO)
from bot.schemas.scoreboard import GameBoxScoreDTO, GameStatus, ScoreboardDTO
from bot.schemas.leaders import LeagueLeadersDTO
from bot.schemas.stats import (GameLogEntryDTO, PlayerAdvancedStatsDTO, PlayerBioDTO,
    PlayerCareerStatsDTO, PlayerSeasonStatsDTO, PlayerSeasonSummaryDTO)
from bot.schemas.team import LeagueStandingsDTO, TeamAdvancedStatsDTO, TeamRosterDTO, TeamMetadataDTO
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from bot.services.screen_data_status import note_read
from bot.services.live_refresh_router import LiveRefreshRouter
from bot.schemas.player_game_batch import PlayerGameBatch
from bot.schemas.finance import FinancialLedger

RESULT_TYPES = {
    "get_financial_ledger": FinancialLedger,
    "get_player_game_batch": PlayerGameBatch,
    "get_team_metadata": TeamMetadataDTO,
    "get_active_player_stats": dict[int, PlayerSeasonStatsDTO],
    "get_active_player_advanced": dict[int, PlayerAdvancedStatsDTO],
    "get_league_leaders": LeagueLeadersDTO,
    "get_player_bio": PlayerBioDTO, "get_current_season_stats": PlayerSeasonStatsDTO | None,
    "get_career_stats": PlayerCareerStatsDTO | None, "get_seasons_list": list[PlayerSeasonSummaryDTO],
    "get_season_detail": PlayerSeasonStatsDTO | None, "get_game_log": list[GameLogEntryDTO],
    "get_advanced_stats": PlayerAdvancedStatsDTO | None, "get_team_roster": TeamRosterDTO | None,
    "get_standings": LeagueStandingsDTO | None, "get_playoffs_summary": SeasonPlayoffsSummaryDTO,
    "get_team_stats": TeamAdvancedStatsDTO | None, "get_league_team_ratings": list[TeamAdvancedStatsDTO],
    "get_historical_all_nba": list[AllNBATeamDTO], "get_all_star_game_summary": AllStarGameSummaryDTO,
    "get_all_rookie_team": AllRookieTeamDTO | None,
    "get_all_defensive_team": AllDefensiveTeamDTO | None, "get_draft_history": SeasonDraftDTO | None,
    "get_scoreboard": ScoreboardDTO, "get_game_box_score": GameBoxScoreDTO,
    "get_scoreboard_fallback": ScoreboardDTO, "get_game_box_score_fallback": GameBoxScoreDTO,
}


def current_season() -> str:
    today = datetime.now(timezone.utc)
    year = today.year if today.month >= 7 else today.year - 1
    return f"{year}-{(year + 1) % 100:02d}"


def archival_request(operation, arguments):
    period = arguments.get("season") or arguments.get("season_id")
    return operation in {
        "get_seasons_list", "get_season_detail", "get_draft_history",
        "get_playoffs_summary", "get_historical_all_nba", "get_all_rookie_team",
        "get_all_defensive_team", "get_all_star_game_summary",
    } or bool(period and period < current_season())


def request_key(operation: str, arguments: dict) -> str:
    if operation not in RESULT_TYPES:
        raise ValueError("unsupported screen operation")
    # Current player datasets have no season argument, but cannot carry across a season boundary.
    period = current_season() if operation in (
        "get_current_season_stats", "get_advanced_stats") else ""
    key = operation + ":" + period + ":" + json.dumps(arguments, sort_keys=True, separators=(",", ":"))
    if len(key) > 300:
        raise ValueError("invalid data key")
    return key


class LocalStatsProvider(BaseStatsProvider):
    async def get_career_metric_inputs(self, player_id: int) -> PlayerSeasonStatsDTO | None:
        from bot.database.archive_read_repository import get_player_career_metric_inputs
        return await asyncio.to_thread(get_player_career_metric_inputs, player_id)

    async def get_team_metadata(self, team_id):
        return await self._read("get_team_metadata", {"team_id": team_id, "season": current_season()})

    async def get_league_leaders(self, season=None):
        return await self._read("get_league_leaders", {"season": season or current_season()})

    def __init__(self, *, session_factory=None, notify: Callable[[], None] | None = None):
        if session_factory is None:
            from bot.database.session import get_session
            session_factory = get_session
        self.session_factory = session_factory
        self.notify = notify
        self.refresh_router = LiveRefreshRouter()

    async def _read(self, operation, arguments, *, force=False, snapshot_id=None):
        from sqlalchemy import select
        queued = False
        refresh_state = None
        next_retry_at = None
        error_code = None
        key = request_key(operation, arguments)
        async with self.session_factory() as session:
            # Historical screens are direct database reads, including negative results.
            # Do not enqueue transport work or let an older snapshot override the archive.
            archival = archival_request(operation, arguments)
            archival = archival or arguments.get('team_id', 1) <= 0 or arguments.get('player_id', 1) < 0
            if operation in ("get_player_bio", "get_career_stats", "get_current_season_stats", "get_advanced_stats"):
                player = await session.get(Player, arguments["player_id"])
                archival = archival or bool(player is not None and not player.is_active)
                if operation == "get_career_stats":
                    archival = archival or player is None
            if archival:
                value = await self._legacy(session, operation, arguments)
                if value is None and RESULT_TYPES[operation] in (
                        list[PlayerSeasonSummaryDTO], list[GameLogEntryDTO], list[TeamAdvancedStatsDTO]):
                    return []
                return value
            repo = SyncRepository(session)
            snapshot = await repo.latest(key, snapshot_id=snapshot_id)
            if snapshot is None and snapshot_id:
                snapshot = await repo.latest(key)
            if operation == "get_game_box_score" and snapshot is not None and snapshot.game_status == "live":
                # LIVE pagination must follow the latest publication, not pin old scores.
                snapshot = await repo.latest(key)
            if operation in ("get_current_season_stats", "get_advanced_stats") and snapshot is None:
                batch_operation = "get_active_player_stats" if operation == "get_current_season_stats" else "get_active_player_advanced"
                batch = await repo.latest(request_key(batch_operation, {"season": current_season()}))
                if batch and batch.fresh_until and batch.fresh_until > datetime.now(timezone.utc):
                    # GP=0 is a valid empty current-season response, not a reason
                    # to download the same whole league again for every player card.
                    raw = batch.payload["value"].get(str(arguments["player_id"]))
                    if not raw:
                        note_read(batch)
                        return None
            stale = snapshot is not None and snapshot.fresh_until is not None and (
                snapshot.fresh_until <= datetime.now(timezone.utc))
            legacy = None
            if snapshot is None:
                legacy = await self._legacy(session, operation, arguments)
                if legacy is not None and await self._static_local(session, operation, arguments):
                    return legacy
            if snapshot is None or stale or force:
                try:
                    refresh_operation, refresh_args = operation, arguments
                    if operation in ("get_current_season_stats", "get_advanced_stats"):
                        refresh_operation = "get_active_player_stats" if operation == "get_current_season_stats" else "get_active_player_advanced"
                        refresh_args = {"season": current_season()}
                    job_id = await self.refresh_router.enqueue(repo, refresh_operation, refresh_args,
                        priority=100 if operation in ("get_scoreboard", "get_game_box_score") else 20,
                        retry_failed=True, respect_retry_at=not force)
                    job = await session.scalar(select(SyncJob).where(SyncJob.id == job_id))
                    if job is not None:
                        error_code = job.last_error
                        next_retry_at = job.next_attempt_at.replace(tzinfo=timezone.utc)
                        refresh_state = ("backoff" if job.state in ("pending", "failed")
                            and error_code and next_retry_at > datetime.now(timezone.utc) else job.state)
                        queued = refresh_state in ("pending", "running")
                except ValueError as exc:
                    if snapshot is None:
                        raise StatsServiceUnavailableError("Очередь обновления занята. Повторите чуть позже.") from exc
                if self.notify:
                    self.notify()
            if operation in ("get_scoreboard", "get_game_box_score"):
                # A manual refresh can be pending while the old snapshot is fresh.
                job = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
                if job is not None:
                    error_code = job.last_error
                    next_retry_at = job.next_attempt_at.replace(tzinfo=timezone.utc)
                    refresh_state = ("backoff" if job.state in ("pending", "failed")
                        and error_code and next_retry_at > datetime.now(timezone.utc) else job.state)
                    queued = refresh_state in ("pending", "running")
            if snapshot is not None:
                result = TypeAdapter(RESULT_TYPES[operation]).validate_python(snapshot.payload["value"])
                if operation == "get_standings" and not any(
                    (team.wins or 0) + (team.losses or 0) > 0
                    for team in result.east + result.west + result.unclassified
                ):
                    membership = await self._legacy(session, operation, arguments)
                    if membership is not None and not membership.results_available:
                        # Membership has its own archive evidence, not the timestamp
                        # or invented results of a preseason API placeholder.
                        note_read(queued=queued, refresh_state=refresh_state,
                                  next_retry_at=next_retry_at)
                        return membership
                note_read(snapshot, stale=stale, queued=queued,
                          refresh_state=refresh_state, next_retry_at=next_retry_at, error_code=error_code)
                if hasattr(type(result), "model_fields"):
                    metadata = {"fetched_at": snapshot.fetched_at, "is_stale": stale,
                        "snapshot_id": snapshot.snapshot_id}
                    result = result.model_copy(update={k: v for k, v in metadata.items()
                        if k in type(result).model_fields})
                return result
            if legacy is not None:
                note_read(stale=True, queued=queued, refresh_state=refresh_state, next_retry_at=next_retry_at, error_code=error_code)
                return legacy
        note_read(unavailable=True, queued=queued, refresh_state=refresh_state, next_retry_at=next_retry_at, error_code=error_code)
        if not queued:
            raise StatsServiceUnavailableError('Источник текущих данных недоступен. Повторите обновление позже.')
        raise StatsServiceUnavailableError(
            "Данные ещё не сохранены. Обновление поставлено в очередь; повторите просмотр позже.")

    async def _legacy(self, session, operation, args):
        """Only explicit persistent datasets, never the transport's network fallback."""
        if operation == "get_team_metadata":
            from bot.database.models import Team
            team = await session.get(Team, args["team_id"])
            if team and team.conference in ("East", "West") and team.division:
                try:
                    return TeamMetadataDTO(team_id=team.id, conference=team.conference, division=team.division)
                except ValueError:
                    return None
        if operation == "get_current_season_stats":
            from bot.database.models import LivePlayerSeason
            row = await session.get(LivePlayerSeason, (args["player_id"], current_season(), "Regular Season"))
            if row is not None and row.totals["gp"]:
                gp = row.totals["gp"]
                values = {field + "_per_game": row.totals[field] / gp if row.totals[field] is not None else None
                          for field in ("pts", "reb", "ast", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta")}
                return PlayerSeasonStatsDTO(season=row.season, gp=gp, observed_games_only=True,
                    min_per_game=row.totals["seconds"] / (60 * gp), **values)
        if operation == "get_career_stats":
            from bot.database.archive_read_repository import get_player_career_stats
            archived = await asyncio.to_thread(get_player_career_stats, args["player_id"])
            if archived is not None:
                return archived
        if operation in ("get_player_bio", "get_career_stats"):
            row = await session.get(Player, args["player_id"])
            if row is None:
                if operation == "get_player_bio" and args["player_id"] < 0:
                    from bot.database.archive_read_repository import get_source_player_bio
                    return await asyncio.to_thread(get_source_player_bio, args["player_id"])
                return None
            if operation == "get_player_bio":
                return PlayerBioDTO(player_id=row.id, name=row.full_name,
                    position=row.position or "—", jersey_number=row.jersey or "—",
                    height=row.height or "—", weight=row.weight or "—",
                    draft=row.draft_info or "Нет данных", college_or_country=row.college or "—",
                    is_active=row.is_active if row.id not in FORCED_RETIRED_PLAYER_IDS else False,
                    team_name="Нет подтверждённой текущей команды" if row.is_active and row.id not in FORCED_RETIRED_PLAYER_IDS else "Статус и текущая команда неизвестны" if row.is_active is None else "Завершил карьеру",
                    photo_url=f"https://cdn.nba.com/headshots/nba/latest/1040x760/{row.id}.png" if row.id > 0 else "")
            return local_career_dto(clean_career_record({k: getattr(row, k) for k in CAREER_FIELDS}))
        if operation == "get_seasons_list":
            from bot.database.archive_read_repository import get_player_season_summaries
            archived = await asyncio.to_thread(get_player_season_summaries, args["player_id"])
            rows = await SeasonRosterRepository(session).get_player_season_appearances(args["player_id"])
            if archived and rows:
                # The approved archive is authoritative for covered seasons; the single DB's
                # API cache may add a newer season that has not reached the static archive.
                by_season = {item.season_id: item for item in archived}
                for row in rows:
                    if row.season not in by_season:
                        by_season[row.season] = PlayerSeasonSummaryDTO(
                            season_id=row.season,
                            team_abbreviation=row.team_tri,
                            gp=row.games_played,
                            pts_per_game=(row.points / row.games_played
                                if row.points is not None and row.games_played else None),
                        )
                return sorted(by_season.values(), key=lambda item: item.season_id, reverse=True)
            if archived:
                return archived
            if not rows:
                return []
            periods = sorted({row.season for row in rows}, reverse=True)
            results = []
            for season in periods:
                splits = [row for row in rows if row.season == season]
                gp = sum(row.games_played for row in splits)
                points = sum(row.points for row in splits) if all(row.points is not None for row in splits) else None
                results.append(PlayerSeasonSummaryDTO(season_id=season,
                    team_abbreviation="/".join(sorted({row.team_tri for row in splits})),
                    gp=gp, pts_per_game=round(points / gp, 1) if points is not None and gp else None,
                    is_traded=len(splits) > 1,
                    traded_teams=sorted({row.team_tri for row in splits}) if len(splits) > 1 else []))
            return results
        if operation == "get_season_detail":
            from bot.database.archive_read_repository import get_player_season_detail
            archived = await asyncio.to_thread(
                get_player_season_detail, args["player_id"], args["season_id"]
            )
            if archived is not None:
                return archived
            rows = await SeasonRosterRepository(session).get_player_teams(args["player_id"], args["season_id"])
            if rows:
                gp = sum(r.games_played for r in rows)
                def total(field):
                    return sum(getattr(r, field) for r in rows) if all(getattr(r, field) is not None for r in rows) else None
                points, fgm, fga, ftm, fta = (total(k) for k in ("points", "fgm", "fga", "ftm", "fta"))
                teams = sorted({r.team_tri for r in rows})
                return PlayerSeasonStatsDTO(season=args["season_id"], gp=gp,
                    team_abbreviation="/".join(teams), is_traded=len(teams) > 1,
                    traded_teams=teams if len(teams) > 1 else [],
                    pts_per_game=round(points / gp, 1) if points is not None else None,
                    ast_per_game=None, fg_pct=round(fgm / fga, 3) if fgm is not None and fga else None,
                    ft_pct=round(ftm / fta, 3) if ftm is not None and fta else None,
                    fgm_per_game=fgm / gp if fgm is not None else None,
                    fga_per_game=fga / gp if fga is not None else None,
                    ftm_per_game=ftm / gp if ftm is not None else None,
                    fta_per_game=fta / gp if fta is not None else None,
                    available_fields=frozenset(k for k, v in (("pts_per_game", points),
                        ("fgm_per_game", fgm), ("fga_per_game", fga), ("ftm_per_game", ftm),
                        ("fta_per_game", fta)) if v is not None))
        if operation == "get_game_log":
            from bot.database.primary_history import game_log
            archived = await asyncio.to_thread(game_log, args["player_id"], args.get("season"),
                                               args.get("season_type", "Regular Season"))
            if archived:
                return archived
            saved = await SyncRepository(session).latest(request_key(operation, args))
            return [GameLogEntryDTO.model_validate(row) for row in saved.payload["value"]] if saved else []
        if operation == "get_team_roster":
            saved = await SeasonRosterRepository(session).get_latest_snapshot(args["team_id"], args["season"])
            if saved:
                return TeamRosterDTO(team_id=saved.team_id, team_name=saved.team_name,
                    team_abbreviation=saved.team_tri, season=saved.season, players=saved.players,
                    fetched_at=saved.fetched_at, source="local_snapshot", is_stale=False)
        rules = {
            "get_historical_all_nba": ("all_nba_history", "get_historical_all_nba_roster"),
            "get_all_star_game_summary": ("all_star_history", "get_all_star_summary"),
            "get_all_rookie_team": ("all_rookie_history", "get_all_rookie_team"),
            "get_all_defensive_team": ("all_defensive_history", "get_all_defensive_team"),
            "get_draft_history": ("draft_history", "get_historical_draft"),
        }
        if operation in rules:
            from importlib import import_module
            module, symbol = rules[operation]
            return await asyncio.to_thread(getattr(import_module("bot.analytics.rules." + module), symbol), args["season"])
        if operation == "get_standings" and args["season"] < current_season():
            from bot.analytics.rules.standings_history import get_historical_standings
            return await asyncio.to_thread(get_historical_standings, args["season"])
        if operation == "get_standings":
            from bot.database.primary_history import rows
            from bot.schemas.team import TeamStandingEntryDTO
            members = await asyncio.to_thread(rows,
                'SELECT * FROM archive_current_team_membership WHERE season=?', (args['season'],))
            if members:
                entries = [TeamStandingEntryDTO(team_id=r['team_id'], team_name=r['team_name'],
                    abbreviation=r['abbreviation'], conference=r['conference'],
                    games_back='—', streak='—', l10='—') for r in members]
                return LeagueStandingsDTO(season=args['season'], results_available=False,
                    east=[r for r in entries if r.conference == 'East'],
                    west=[r for r in entries if r.conference == 'West'])
        if operation == "get_playoffs_summary":
            from bot.analytics.rules.playoffs_history import build_playoffs_summary
            return await asyncio.to_thread(build_playoffs_summary, args["season"])
        if operation in ("get_team_stats", "get_league_team_ratings"):
            from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
            ratings = await TeamRatingsRepository(session).get_by_season(args["season"])
            if not ratings and args["season"] < current_season():
                from bot.analytics.rules.team_ratings_history import calculate_historical_team_ratings
                ratings = await asyncio.to_thread(calculate_historical_team_ratings, args["season"])
            if operation == "get_team_stats":
                return next((r for r in ratings if r.team_id == args["team_id"]), None)
            return ratings or None
        return None

    async def _static_local(self, session, operation, args):
        if operation == "get_team_metadata":
            return True  # _legacy only returns an existing, classified team.
        if operation in ("get_player_bio", "get_career_stats", "get_seasons_list"):
            row = await session.get(Player, args["player_id"])
            return row is not None and (not row.is_active or row.id in FORCED_RETIRED_PLAYER_IDS)
        period = args.get("season") or args.get("season_id")
        return bool(period and period < current_season())

    async def refresh(self, operation: str, arguments: dict, *, priority=50, retry_failed=False,
                      respect_retry_at=False):
        """A UI refresh schedules work without waiting for a source or requiring a snapshot."""
        if archival_request(operation, arguments) or arguments.get('team_id', 1) <= 0 or arguments.get('player_id', 1) < 0:
            return
        async with self.session_factory() as session:
            if operation in ("get_player_bio", "get_career_stats", "get_current_season_stats", "get_advanced_stats"):
                player = await session.get(Player, arguments["player_id"])
                if player is not None and not player.is_active:
                    return
                if operation == "get_career_stats" and player is None:
                    return
            await self.refresh_router.enqueue(SyncRepository(session), operation, arguments,
                priority=priority, retry_failed=retry_failed, respect_retry_at=respect_retry_at)
        if self.notify:
            self.notify()

    async def get_player_bio(self, player_id):
        bio = await self._read("get_player_bio", {"player_id": player_id})
        from bot.database.models import PlayerStatusEvidence
        async with self.session_factory() as session:
            evidence = await session.get(PlayerStatusEvidence, player_id)
        if bio is not None and evidence is not None:
            status = False if evidence.status in ('retired','historical','never_played_nba') else True if evidence.status in ('active','free_agent') else None
            bio = bio.model_copy(update={'is_active':status, 'status_source':evidence.source_url,
                'status_effective_at':evidence.effective_at, 'nba_status':evidence.status,
                **({'team_name':'Завершил карьеру' if evidence.status=='retired' else 'Нет текущей команды NBA'} if status is False else {})})
        from bot.database.archive_read_repository import get_player_archive_draft
        draft = await asyncio.to_thread(get_player_archive_draft, player_id)
        return bio.model_copy(update={'draft':draft}) if bio is not None and draft else bio

    async def get_current_season_stats(self, player_id):
        value = await self._read("get_current_season_stats", {"player_id": player_id})
        if value is not None:
            from bot.analytics.season_context import get_season_context
            value = value.model_copy(update=await asyncio.to_thread(get_season_context, player_id, value.season))
        return value

    async def get_career_stats(self, player_id):
        return await self._read("get_career_stats", {"player_id": player_id})

    async def get_seasons_list(self, player_id):
        values = await self._read("get_seasons_list", {"player_id": player_id})
        async with self.session_factory() as session:
            snapshot = await SyncRepository(session).latest(request_key(
                "get_current_season_stats", {"player_id": player_id}))
        if snapshot:
            current = PlayerSeasonStatsDTO.model_validate(snapshot.payload["value"])
            if current.season == current_season() and current.gp:
                summary = PlayerSeasonSummaryDTO(season_id=current.season,
                    team_abbreviation=current.team_abbreviation, gp=current.gp,
                    pts_per_game=current.pts_per_game, reb_per_game=current.reb_per_game,
                    ast_per_game=current.ast_per_game, is_traded=current.is_traded,
                    traded_teams=current.traded_teams, latest_team_id=current.latest_team_id)
                values = [summary] + [item for item in values if item.season_id != current.season]
        return values

    async def get_season_detail(self, player_id, season_id):
        if season_id == current_season():
            return await self.get_current_season_stats(player_id)
        value = await self._read("get_season_detail", {"player_id": player_id, "season_id": season_id})
        if value is not None:
            from bot.analytics.season_context import get_season_context
            context = await asyncio.to_thread(get_season_context, player_id, season_id)
            value = value.model_copy(update=context)
        return value

    async def get_game_log(self, player_id, limit=5, season=None, season_type="Regular Season"):
        from bot.services.recent_player_games import read_recent_player_games
        return await read_recent_player_games(self, player_id, limit, season, season_type)

    async def get_advanced_stats(self, player_id, season=None):
        if season and season != current_season():
            from bot.database.archive_read_repository import get_player_archive_advanced
            value = await asyncio.to_thread(get_player_archive_advanced, player_id, season)
        else:
            value = await self._read("get_advanced_stats", {"player_id": player_id})
        if value is not None and value.season and value.season != 'Career':
            from bot.analytics.season_context import get_season_context
            value = value.model_copy(update=await asyncio.to_thread(get_season_context, player_id, value.season))
        return value

    async def get_team_roster(self, team_id, season=None):
        return await self._read("get_team_roster", {"team_id": team_id, "season": season or current_season()})

    async def get_standings(self, season=None):
        return await self._read("get_standings", {"season": season or current_season()})

    async def get_playoffs_summary(self, season):
        return await self._read("get_playoffs_summary", {"season": season})

    async def get_team_stats(self, team_id, season=None):
        if (season or current_season()) == current_season():
            ratings = await self.get_league_team_ratings(season)
            return next((row for row in ratings or [] if row.team_id == team_id), None)
        return await self._read("get_team_stats", {"team_id": team_id, "season": season or current_season()})

    async def get_league_team_ratings(self, season=None, force_refresh=False):
        return await self._read("get_league_team_ratings", {"season": season or current_season(),
            "force_refresh": False}, force=force_refresh)

    async def get_historical_all_nba(self, season):
        return await self._read("get_historical_all_nba", {"season": season})

    async def get_all_star_game_summary(self, season):
        return await self._read("get_all_star_game_summary", {"season": season})

    async def get_all_rookie_team(self, season):
        return await self._read("get_all_rookie_team", {"season": season})

    async def get_all_defensive_team(self, season):
        return await self._read("get_all_defensive_team", {"season": season})

    async def get_draft_history(self, season):
        return await self._read("get_draft_history", {"season": season})

    async def get_scoreboard(self, game_date=None):
        day = game_date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        board = await self._read("get_scoreboard", {"game_date": day})
        games = []
        phases = {"scheduled": 1, "live": 2, "final": 3}
        async with self.session_factory() as session:
            repo = SyncRepository(session)
            for game in board.games:
                saved = await repo.latest(request_key("get_game_box_score", {"game_id": game.game_id}))
                if saved is None or saved.source_version != "stats-web-v3":
                    games.append(game)
                    continue
                box = GameBoxScoreDTO.model_validate(saved.payload["value"])
                if (box.status == "scheduled" or box.game_date != board.date_str or
                        (box.home_team.team_id, box.away_team.team_id) !=
                        (game.home_team_id, game.away_team_id) or
                        phases[box.status] < phases[game.status.value]):
                    games.append(game)
                    continue
                # One accepted game-page snapshot supplies every live score
                # surface. Keep the board's own date/receipt time and schedule.
                games.append(game.model_copy(update={
                    "home_score": box.home_team.total_score,
                    "away_score": box.away_team.total_score,
                    "status": GameStatus(box.status), "game_clock": box.game_clock,
                    "home_periods": box.home_team.periods, "away_periods": box.away_team.periods,
                    "home_ot": box.home_team.ot, "away_ot": box.away_team.ot,
                    "score_fetched_at": saved.fetched_at,
                    "score_is_stale": bool(saved.fresh_until and saved.fresh_until <= datetime.now(timezone.utc)),
                }))
        return board.model_copy(update={"games": games})

    async def get_game_date(self, game_id: str, fallback_date: str = "") -> str:
        """Return the match's NBA date from local snapshots without network or enqueue."""
        async with self.session_factory() as session:
            repo = SyncRepository(session)
            board = await repo.scoreboard_for_game(game_id)
            if board is not None:
                return board.payload["value"]["date_str"]
            box = await repo.latest(request_key("get_game_box_score", {"game_id": game_id}))
            if box is not None and box.payload["value"].get("game_date"):
                return box.payload["value"]["game_date"]
        return fallback_date

    async def get_game_box_score(self, game_id, *, snapshot_id=None):
        if not isinstance(game_id, str) or len(game_id) != 10 or not game_id.isdigit():
            raise StatsServiceUnavailableError("Некорректный идентификатор матча.")
        return await self._read("get_game_box_score", {"game_id": game_id}, snapshot_id=snapshot_id)

    async def invalidate_scoreboard_cache(self, date_str=None):
        day = date_str or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        try:
            board = await self.get_scoreboard(day)
            # Refresh scores through the same durable NBA.com jobs as Box Score,
            # instead of waiting exclusively on the separate daily-board source.
            for game in board.games:
                if game.status == GameStatus.LIVE:
                    await self.refresh("get_game_box_score", {"game_id": game.game_id},
                                       priority=100, retry_failed=True, respect_retry_at=True)
        except StatsServiceUnavailableError:
            pass  # enqueue happened; invalidation never waits for a remote answer
        try:
            await self._read("get_scoreboard", {"game_date": day}, force=True)
        except StatsServiceUnavailableError:
            pass


def local_career_dto(record: dict) -> PlayerCareerStatsDTO | None:
    """Read persisted totals without fabricating missing metrics or historical 3P."""
    gp = record.get("gp_career")
    if not gp or any(record.get(k) is None for k in ("pts_career", "reb_career", "ast_career")):
        return None
    values = dict(gp_total=gp, pts_total=record["pts_career"], reb_total=record["reb_career"],
        ast_total=record["ast_career"], fg_pct=record.get("fg_pct"),
        fg3_pct=record.get("fg3_pct"), ft_pct=record.get("ft_pct"))
    payload = record.get("career_payload")
    if isinstance(payload, dict):
        sets = payload.get("resultSets", [])
        if isinstance(sets, dict):
            sets = [sets]
        totals = next((rs for rs in sets if rs.get("name") == "CareerTotalsRegularSeason"), None)
        if totals and totals.get("rowSet"):
            raw = dict(zip(totals["headers"], totals["rowSet"][0]))
            # Require consistency with trusted scalar totals, never mix different periods.
            if raw.get("GP") == gp and all(raw.get(k) == values[v] for k, v in
                    (("PTS", "pts_total"), ("REB", "reb_total"), ("AST", "ast_total"))):
                meaningful = bool(raw.get("FGA")) or bool(raw.get("MIN"))
                if meaningful:
                    for raw_key, key in (("MIN", "min_total"), ("STL", "stl_total"), ("BLK", "blk_total")):
                        value = raw.get(raw_key)
                        values[key] = value if value is not None and (value != 0 or raw_key != "MIN") else None
                    for attempts, made, key in (("FGA", "FGM", "fg_pct"),
                            ("FTA", "FTM", "ft_pct"), ("FG3A", "FG3M", "fg3_pct")):
                        if raw.get(attempts) and raw.get(made) is not None:
                            values[key] = round(raw[made] / raw[attempts], 3)
                        elif raw.get(attempts) == 0:
                            values[key] = None
    for total, average in (("pts_total", "pts_per_game"), ("reb_total", "reb_per_game"),
            ("ast_total", "ast_per_game"), ("min_total", "min_per_game"),
            ("stl_total", "stl_per_game"), ("blk_total", "blk_per_game")):
        if values.get(total) is not None:
            values[average] = round(values[total] / gp, 1)
    return PlayerCareerStatsDTO(**values)
