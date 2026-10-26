"""Local-only implementation of the screen contract. No network adapter is imported.

Missing/stale reads enqueue one durable job. Background transport is wired separately.
"""
import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import bindparam, select

from bot.database.career_dto import local_career_dto as local_career_dto
from bot.database.models import Player, PlayerStatusEvidence
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS
from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import (
    RESULT_TYPES,
    archival_request,
    current_season,
    request_key,
    result_adapter,
)
from bot.schemas.player import PlayerHeaderDTO
from bot.schemas.scoreboard import GameStatus
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerSeasonStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.base_stats_provider import (
    BaseStatsProvider,
    StatsServiceUnavailableError,
)
from bot.services.live_refresh_router import LiveRefreshRouter
from bot.services.screen_data_status import note_read
from bot.services.shared_reads import SharedReads, share_read

_PLAYER_ACTIVITY = select(Player.is_active).where(Player.id == bindparam('activity_player_id'))
_PLAYER_HEADER = select(
    Player.full_name, Player.is_active, PlayerStatusEvidence.status,
    PlayerStatusEvidence.source_url, PlayerStatusEvidence.effective_at,
).outerjoin(PlayerStatusEvidence, PlayerStatusEvidence.player_id == Player.id).where(
    Player.id == bindparam('header_player_id'))

class LocalStatsProvider(BaseStatsProvider):
    @share_read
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
        self._shared_reads = SharedReads()

    @share_read
    async def _player_activity(self, player_id):
        """Coalesce overlapping routing checks; retain no completed status."""
        async with self.session_factory() as session:
            row = (await session.execute(_PLAYER_ACTIVITY,
                {'activity_player_id': player_id})).one_or_none()
        # None is an absent identity; (None,) is an existing unknown status.
        return tuple(row) if row is not None else None

    @share_read
    async def get_player_header(self, player_id):
        # Read accepted catalogue identity and status in one statement. No
        # source request, draft lookup or completed-status cache is involved.
        async with self.session_factory() as session:
            row = (await session.execute(_PLAYER_HEADER,
                {'header_player_id': player_id})).one_or_none()
        if row is None:
            return await super().get_player_header(player_id)
        name, active, status, source, effective = row
        if status is not None:
            active = (False if status in ('retired', 'historical', 'never_played_nba')
                      else True if status in ('active', 'free_agent') else None)
        return PlayerHeaderDTO(player_id=player_id, name=name, is_active=active,
                               nba_status=status, status_source=source,
                               status_effective_at=effective)

    @share_read
    async def _read(self, operation, arguments, *, force=False, snapshot_id=None, enqueue_refresh=True):
        return await self._read_observation(operation, arguments, force=force,
            snapshot_id=snapshot_id, enqueue_refresh=enqueue_refresh)

    async def _read_observation(self, operation, arguments, *, force=False, snapshot_id=None, enqueue_refresh=True):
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
                activity = await self._player_activity(arguments["player_id"])
                archival = archival or bool(activity is not None and not activity[0])
                if operation == "get_career_stats":
                    archival = archival or activity is None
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
            if operation == "get_standings" and snapshot is not None and not stale:
                from bot.services.standings_refresh import standings_need_refresh
                stale = await standings_need_refresh(repo, snapshot, arguments["season"])
            legacy = None
            if snapshot is None:
                legacy = await self._legacy(session, operation, arguments)
                if legacy is not None and await self._static_local(session, operation, arguments):
                    return legacy
            if enqueue_refresh and (snapshot is None or stale or force):
                try:
                    refresh_operation, refresh_args = operation, arguments
                    if operation in ("get_current_season_stats", "get_advanced_stats"):
                        refresh_operation = "get_active_player_stats" if operation == "get_current_season_stats" else "get_active_player_advanced"
                        refresh_args = {"season": current_season()}
                    job_id = await self.refresh_router.enqueue(repo, refresh_operation, refresh_args,
                        priority=100 if operation in ("get_scoreboard", "get_game_box_score") else 20,
                        retry_failed=True, respect_retry_at=not force)
                    job = await repo.get_job_by_id(job_id)
                    if job is not None:
                        error_code = job.last_error
                        next_retry_at = job.next_attempt_at.replace(tzinfo=timezone.utc)
                        refresh_state = ("backoff" if job.state in ("pending", "failed")
                            and error_code and next_retry_at > datetime.now(timezone.utc) else job.state)
                        queued = refresh_state in ("pending", "running")
                except ValueError as exc:
                    if snapshot is None:
                        if legacy is not None:
                            note_read(stale=True, queued=False, error_code=str(exc))
                            return legacy
                        raise StatsServiceUnavailableError("Очередь обновления занята. Повторите чуть позже.") from exc
                if self.notify:
                    self.notify()
            if operation in ("get_scoreboard", "get_game_box_score"):
                # A manual refresh can be pending while the old snapshot is fresh.
                job = await repo.get_job_by_key(key)
                if job is not None:
                    error_code = job.last_error
                    next_retry_at = job.next_attempt_at.replace(tzinfo=timezone.utc)
                    refresh_state = ("backoff" if job.state in ("pending", "failed")
                        and error_code and next_retry_at > datetime.now(timezone.utc) else job.state)
                    queued = refresh_state in ("pending", "running")
            if snapshot is not None:
                result = result_adapter(operation).validate_python(snapshot.payload["value"])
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
                        "snapshot_id": snapshot.snapshot_id, "fresh_until": snapshot.fresh_until}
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
        """Compatibility facade for the explicit persistent reader catalog."""
        from bot.services.local_legacy_readers import read_legacy

        return await read_legacy(session, operation, args)

    async def _static_local(self, session, operation, args):
        if operation == "get_team_metadata":
            return True  # _legacy only returns an existing, classified team.
        if operation in ("get_player_bio", "get_career_stats", "get_seasons_list"):
            activity = await self._player_activity(args["player_id"])
            return activity is not None and (not activity[0] or args['player_id'] in FORCED_RETIRED_PLAYER_IDS)
        period = args.get("season") or args.get("season_id")
        return bool(period and period < current_season())

    async def refresh(self, operation: str, arguments: dict, *, priority=50, retry_failed=False,
                      respect_retry_at=False):
        """A UI refresh schedules work without waiting for a source or requiring a snapshot."""
        if archival_request(operation, arguments) or arguments.get('team_id', 1) <= 0 or arguments.get('player_id', 1) < 0:
            return
        async with self.session_factory() as session:
            if operation in ("get_player_bio", "get_career_stats", "get_current_season_stats", "get_advanced_stats"):
                activity = await self._player_activity(arguments["player_id"])
                if activity is not None and not activity[0]:
                    return
                if operation == "get_career_stats" and activity is None:
                    return
            await self.refresh_router.enqueue(SyncRepository(session), operation, arguments,
                priority=priority, retry_failed=retry_failed, respect_retry_at=respect_retry_at)
        if self.notify:
            self.notify()

    @share_read
    async def get_player_bio(self, player_id):
        from bot.database.archive_read_repository import get_player_archive_draft
        from bot.database.models import PlayerStatusEvidence
        from bot.services.parallel_reads import parallel_reads

        async def read_evidence():
            async with self.session_factory() as session:
                return await session.get(PlayerStatusEvidence, player_id)

        bio, evidence, draft = await parallel_reads(
            self._read_observation("get_player_bio", {"player_id": player_id}),
            read_evidence(),
            asyncio.to_thread(get_player_archive_draft, player_id),
        )
        if bio is not None and evidence is not None:
            status = False if evidence.status in ('retired','historical','never_played_nba') else True if evidence.status in ('active','free_agent') else None
            bio = bio.model_copy(update={'is_active':status, 'status_source':evidence.source_url,
                'status_effective_at':evidence.effective_at, 'nba_status':evidence.status,
                **({'team_name':'Завершил карьеру' if evidence.status=='retired' else 'Нет текущей команды NBA'} if status is False else {})})
        return bio.model_copy(update={'draft':draft}) if bio is not None and draft else bio

    @share_read
    async def get_current_season_stats(self, player_id):
        value = await self._read_observation("get_current_season_stats", {"player_id": player_id})
        if value is not None:
            from bot.database.season_benchmarks import get_season_context
            value = value.model_copy(update=await asyncio.to_thread(get_season_context, player_id, value.season))
        return value

    async def get_career_stats(self, player_id):
        return await self._read("get_career_stats", {"player_id": player_id})

    @share_read
    async def get_seasons_list(self, player_id):
        values = await self._read_observation("get_seasons_list", {"player_id": player_id})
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

    @share_read
    async def get_season_detail(self, player_id, season_id):
        if season_id == current_season():
            return await self.get_current_season_stats(player_id)
        value = await self._read_observation("get_season_detail", {"player_id": player_id, "season_id": season_id})
        if value is not None:
            from bot.database.season_benchmarks import get_season_context
            context = await asyncio.to_thread(get_season_context, player_id, season_id)
            value = value.model_copy(update=context)
        return value

    @share_read
    async def get_game_log(self, player_id, limit=5, season=None, season_type="Regular Season"):
        from bot.services.recent_player_games import read_recent_player_games
        return await read_recent_player_games(self, player_id, limit, season, season_type)

    @share_read
    async def get_advanced_stats(self, player_id, season=None):
        if season and season != current_season():
            from bot.database.archive_read_repository import get_player_archive_advanced
            value = await asyncio.to_thread(get_player_archive_advanced, player_id, season)
        else:
            value = await self._read_observation("get_advanced_stats", {"player_id": player_id})
        if value is not None and value.season and value.season != 'Career':
            from bot.database.season_benchmarks import get_season_context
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

    @share_read
    async def get_scoreboard(self, game_date=None, *, enqueue_refresh=True):
        day = game_date or datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        board = await self._read_observation("get_scoreboard", {"game_date": day}, enqueue_refresh=enqueue_refresh)
        games = []
        phases = {"scheduled": 1, "live": 2, "final": 3}
        async with self.session_factory() as session:
            repo = SyncRepository(session)
            box_keys = {
                game.game_id: request_key("get_game_box_score", {"game_id": game.game_id})
                for game in board.games
            }
            saved_boxes = await repo.scoreboard_overlays(list(box_keys.values()))
            for game in board.games:
                saved = saved_boxes.get(box_keys[game.game_id])
                if saved is None:
                    games.append(game)
                    continue
                box = saved.score
                if (box.game_id != game.game_id or box.status == "scheduled" or box.game_date != board.date_str or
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
                    "home_periods": list(box.home_team.periods), "away_periods": list(box.away_team.periods),
                    "home_ot": list(box.home_team.ot), "away_ot": list(box.away_team.ot),
                    "score_fetched_at": saved.fetched_at,
                    "score_is_stale": bool(saved.fresh_until and saved.fresh_until <= datetime.now(timezone.utc)),
                }))
        return board.model_copy(update={"games": games})

    @share_read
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
