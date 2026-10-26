"""Daily local-first coverage, including players who have never been opened in the UI."""
import time
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

from sqlalchemy import func, select

from bot.database.models import DataSnapshot, LivePlayerGame, Player, SyncJob, Team
from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import RESULT_TYPES, current_season, request_key
from bot.services.refresh_policy import refresh_policy

if TYPE_CHECKING:
    from bot.services.local_stats_provider import LocalStatsProvider

STATIC_OPERATIONS = frozenset({"get_seasons_list", "get_season_detail",
    "get_playoffs_summary", "get_historical_all_nba", "get_all_star_game_summary",
    "get_all_rookie_team", "get_all_defensive_team", "get_draft_history"})
BATCH_OPERATIONS = frozenset({"get_current_season_stats", "get_game_log", "get_team_stats",
    "get_standings", "get_league_team_ratings", "get_league_leaders", "get_active_player_stats",
    "get_player_game_batch", "get_active_player_advanced", "get_advanced_stats"})


def coverage_registry() -> dict[str, str]:
    policies = {operation: "archive:local" for operation in STATIC_OPERATIONS}
    policies.update({operation: "daily:league_batch" for operation in BATCH_OPERATIONS})
    policies.update({"get_player_bio": "weekly:all_active", "get_career_stats": "weekly:all_active;final:regular_participants;archive:retired",
        "get_financial_ledger": "daily:06_utc;startup:missing;release:30_verified_teams",
        "get_team_roster": "daily:30_teams", "get_team_metadata": "monthly:30_teams",
        "get_scoreboard": "adaptive:30_seconds_live", "get_game_box_score": "60_seconds:all_live",
        "get_scoreboard_fallback": "legacy:canonical", "get_game_box_score_fallback": "legacy:canonical"})
    if set(policies) != set(RESULT_TYPES):
        raise ValueError("every screen operation needs an explicit background policy")
    return policies


class DailyCoverageScheduler:
    def __init__(self, local: "LocalStatsProvider") -> None:
        self.local = local
        self._last_tick = 0.0

    async def tick(self, *, force: bool = False) -> None:
        if not force and time.monotonic() - self._last_tick < 300:
            return
        season = current_season()
        now = datetime.now(timezone.utc)
        async with self.local.session_factory() as session:
            paused = {key for key, state, retry in (await session.execute(select(
                SyncJob.data_key, SyncJob.state, SyncJob.next_attempt_at))).all()
                if state in ("pending", "running") or (state == "failed" and retry > now.replace(tzinfo=None))}
            players = list(await session.scalars(select(Player.id).where(Player.is_active.is_(True), Player.id > 0)))
            teams = list(await session.scalars(select(Team.id).where(Team.id.between(1610612737, 1610612766))))
            requests = [(op, {"team_id": tid, "season": season}, refresh_policy(op).interval_seconds)
                         for tid in teams for op in ("get_team_roster", "get_team_metadata")]
            # Independent of daily completion markers: an official league table
            # may have been fetched before a late FINAL, or lag behind it.
            from bot.services.standings_refresh import STANDINGS_REFRESH_SECONDS
            requests.insert(0, ("get_standings", {"season": season}, STANDINGS_REFRESH_SECONDS))
            requests[1:1] = [
                (op, {"season": season, **({"force_refresh": False} if op == "get_league_team_ratings" else {})},
                 refresh_policy(op).interval_seconds)
                for op in ("get_league_leaders", "get_league_team_ratings", "get_active_player_stats", "get_active_player_advanced")
            ]
            from bot.config import config
            if config.finance_source != "disabled":
                key = request_key("get_financial_ledger", {"season": season})
                job = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
                cutoff = now.replace(hour=6, minute=0, second=0, microsecond=0)
                if now < cutoff:
                    cutoff -= timedelta(days=1)
                attempted_today = job is not None and job.state in ("completed", "failed") and job.updated_at >= cutoff.replace(tzinfo=None)
                if not attempted_today:
                    requests.insert(0, ("get_financial_ledger", {"season": season}, 0))
            # A game's accepted revision invalidates only the participating careers.
            played = dict((await session.execute(select(LivePlayerGame.player_id,
                func.max(DataSnapshot.fetched_at)).join(DataSnapshot,
                    DataSnapshot.id == LivePlayerGame.snapshot_id).where(
                        LivePlayerGame.competition == "Regular Season",
                        LivePlayerGame.season == season, DataSnapshot.accepted.is_(True))
                .group_by(LivePlayerGame.player_id))).all())
            for pid in players:
                op = "get_career_stats"
                snapshot = await SyncRepository(session).latest(request_key(op, {"player_id": pid}))
                changed = pid in played and (snapshot is None or
                    played[pid] > snapshot.fetched_at.replace(tzinfo=None))
                requests.append((op, {"player_id": pid}, 0 if changed else refresh_policy(op).interval_seconds))
            requests += [("get_player_bio", {"player_id": pid}, refresh_policy("get_player_bio").interval_seconds)
                         for pid in players]
            enqueued = 0
            for operation, arguments, ttl in requests:
                if enqueued >= 100:
                    break
                key = request_key(operation, arguments)
                if key in paused:
                    continue
                repo = SyncRepository(session)
                snapshot = await repo.latest(key)
                if (snapshot and now - snapshot.fetched_at < timedelta(seconds=ttl)
                        and (snapshot.fresh_until is None or snapshot.fresh_until > now)):
                    if operation != "get_standings":
                        continue
                    from bot.services.standings_refresh import standings_need_refresh
                    if not await standings_need_refresh(repo, snapshot, season, now=now):
                        continue
                await repo.enqueue(key, operation, arguments,
                    priority=refresh_policy(operation).priority, retry_failed=True, respect_retry_at=True)
                enqueued += 1
        self._last_tick = time.monotonic()
        if self.local.notify:
            self.local.notify()
