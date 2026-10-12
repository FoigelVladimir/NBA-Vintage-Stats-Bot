"""Background adaptive live daemon and nightly audit service for NBA Stats Bot.

Features:
- Adaptive Polling FSM (IDLE, PRE_GAME, LIVE_ACTION, FINAL_BURST).
- Interest-Driven Box Score Queue (prioritizes games watched in last 3 mins).
- Post-Game Sync: automatically triggers UPSERT for active player stats after FINAL.
- Nightly Audit: updates standings and pre-warms cache for top league stars.
"""
import asyncio
from datetime import datetime, time, timedelta, timezone
from enum import Enum
import logging
import time as time_module
from typing import Optional

from bot.schemas.scoreboard import ScoreboardDTO
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.cache_service import CacheService

logger = logging.getLogger(__name__)

# Top stars for cache pre-warming during nightly audit
TOP_50_STARS: list[int] = [
    2544,     # LeBron James
    201939,   # Stephen Curry
    201142,   # Kevin Durant
    203507,   # Giannis Antetokounmpo
    203999,   # Nikola Jokic
    1629029,  # Luka Doncic
    1628983,  # Shai Gilgeous-Alexander
    1628369,  # Jayson Tatum
    1641705,  # Victor Wembanyama
    1630162,  # Anthony Edwards
    1628973,  # Jalen Brunson
    1626164,  # Devin Booker
    203076,   # Anthony Davis
    1628378,  # Donovan Mitchell
    1630169,  # Tyrese Haliburton
    203954,   # Joel Embiid
    1630178,  # Tyrese Maxey
    1631096,  # Chet Holmgren
    1631094,  # Paolo Banchero
    1629630,  # Ja Morant
    1627759,  # Jaylen Brown
    1627783,  # Pascal Siakam
    1629636,  # Darius Garland
    1630595,  # Cade Cunningham
    1630559,  # Austin Reaves
    1642258,  # Zaccharie Risacher
    1642843,  # Cooper Flagg
]


class LiveFSMState(str, Enum):
    IDLE = "IDLE"                # No games today / off-season (poll every 3600s)
    PRE_GAME = "PRE_GAME"        # First known game <= 3min away
    LIVE_ACTION = "LIVE_ACTION"  # At least one game LIVE (configured cadence)
    FINAL_BURST = "FINAL_BURST"  # All games just finished (final fetch, ttl=None)


class LiveDaemon:
    """Adaptive polling FSM and interest-driven Live Daemon."""

    def __init__(self, stats_provider: Optional[BaseStatsProvider] = None) -> None:
        self.stats_provider = stats_provider
        self.state: LiveFSMState = LiveFSMState.IDLE
        self.active_watched_games: dict[str, float] = {}  # game_id -> last_viewed_epoch
        self.last_poll_time: Optional[float] = None
        self.is_running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._nightly_task: Optional[asyncio.Task] = None
        self._sync_tasks: dict[str, asyncio.Task] = {}
        self._synced_games: set[str] = set()
        self._scoreboard_date: Optional[str] = None
        self._final_burst_date: Optional[str] = None
        self.sync_scheduler = None

    def mark_game_watched(self, game_id: str) -> None:
        """Mark a game as actively opened by a user."""
        self.active_watched_games[str(game_id)] = time_module.time()

    def is_game_watched(self, game_id: str, window_seconds: float = 180.0) -> bool:
        """Check if game was watched in the last 3 minutes."""
        ts = self.active_watched_games.get(str(game_id), 0.0)
        return (time_module.time() - ts) <= window_seconds

    def compute_next_state(self, scoreboard: Optional[ScoreboardDTO]) -> LiveFSMState:
        """Compute the FSM state based on the current scoreboard status."""
        if not scoreboard or not scoreboard.games:
            return LiveFSMState.IDLE

        has_live = False
        all_final = True
        has_upcoming = False
        soonest_upcoming_seconds = float("inf")

        now_utc = datetime.now(timezone.utc)

        for g in scoreboard.games:
            status_val = getattr(g.status, "value", str(g.status)).lower()
            if status_val == "live":
                has_live = True
                all_final = False
            elif status_val == "final":
                pass
            else:
                all_final = False
                has_upcoming = True
                if g.start_time_utc is None:
                    continue
                else:
                    start = g.start_time_utc
                    if start.tzinfo is None:
                        start = start.replace(tzinfo=timezone.utc)
                    soonest_upcoming_seconds = min(
                        soonest_upcoming_seconds, (start - now_utc).total_seconds()
                    )

        if has_live:
            return LiveFSMState.LIVE_ACTION

        if all_final:
            return (
                LiveFSMState.IDLE
                if self._final_burst_date == scoreboard.date_str
                else LiveFSMState.FINAL_BURST
            )

        from bot.services.live_policy import PREGAME_LEAD

        if has_upcoming and soonest_upcoming_seconds <= PREGAME_LEAD.total_seconds():
            return LiveFSMState.PRE_GAME

        return LiveFSMState.IDLE

    def get_poll_interval(self, state: Optional[LiveFSMState] = None) -> int:
        """Return poll interval in seconds for the given FSM state."""
        target = state or self.state
        if target == LiveFSMState.LIVE_ACTION:
            from bot.services.live_policy import configured_live_policy
            return configured_live_policy().scoreboard_seconds
        elif target == LiveFSMState.PRE_GAME:
            return 60
        elif target == LiveFSMState.FINAL_BURST:
            return 60
        return 3600

    async def poll_once(self, target_date: Optional[str] = None) -> Optional[ScoreboardDTO]:
        """Execute a single adaptive polling cycle with zero user wait."""
        if not self.stats_provider:
            return None

        try:
            sb: ScoreboardDTO = await self.stats_provider.get_scoreboard(target_date)
            if self._scoreboard_date != sb.date_str:
                self._scoreboard_date = sb.date_str
                self._synced_games.clear()
            cutoff = time_module.time() - 180.0
            self.active_watched_games = {
                game_id: viewed for game_id, viewed in self.active_watched_games.items()
                if viewed >= cutoff
            }
            new_state = self.compute_next_state(sb)
            self.state = new_state
            if new_state == LiveFSMState.FINAL_BURST:
                self._final_burst_date = sb.date_str
            self.last_poll_time = time_module.time()

            # Interest-driven traditional box score fetching for actively watched games
            if sb and sb.games:
                for g in sb.games:
                    if self.is_game_watched(g.game_id):
                        try:
                            await self.stats_provider.get_game_box_score(g.game_id)
                        except Exception as exc:
                            logger.debug(f"Interest-driven box score fetch skipped: {exc}")

                    # Post-Game Sync trigger
                    status_val = getattr(g.status, "value", str(g.status)).lower()
                    if (status_val == "final" and g.game_id not in self._synced_games
                            and g.game_id not in self._sync_tasks):
                        # Zero data pollution guard: Preseason games (prefix '001') do NOT trigger post_game_sync of career regular season stats
                        if not g.game_id.startswith("001"):
                            task = asyncio.create_task(self._sync_finished_game(g.game_id))
                            self._sync_tasks[g.game_id] = task
                            task.add_done_callback(
                                lambda done, game_id=g.game_id: self._sync_tasks.pop(game_id, None)
                            )

            return sb
        except Exception as exc:
            logger.warning(f"LiveDaemon poll_once warning: {exc}")
            return None

    async def _sync_finished_game(self, game_id: str) -> None:
        """Retry an incomplete sync on a later poll instead of marking it done early."""
        if await self.post_game_sync(game_id) > 0:
            self._synced_games.add(game_id)

    async def _refresh_player(self, player_id: int) -> None:
        """Evict stale player slices before fetching fresh career statistics."""
        cache = getattr(self.stats_provider, "cache", None)
        if isinstance(cache, CacheService):
            await cache.invalidate_prefix(f"stats:{player_id}:")
        await self.stats_provider.get_career_stats(player_id)

    async def post_game_sync(self, game_id: str) -> int:
        """Post-game sync: background update of player career stats for participants."""
        if not game_id or not game_id.startswith(("002", "004")):
            logger.info(f"Skipping post_game_sync for preseason game {game_id}")
            return 0

        logger.info(f"🔄 Post-game sync triggered for game {game_id}")
        if not self.stats_provider:
            return 0

        synced_count = 0
        incomplete = False
        try:
            from bot.services.local_stats_provider import LocalStatsProvider
            if isinstance(self.stats_provider, LocalStatsProvider):
                await self.stats_provider.refresh("get_game_box_score", {"game_id": game_id},
                    priority=90, retry_failed=True, respect_retry_at=True)
                # Accepted protocols are ingested atomically by SyncRepository.publish.
                return 0
            cache = getattr(self.stats_provider, "cache", None)
            if isinstance(cache, CacheService):
                await cache.delete(f"stats:game:{game_id}:boxscore")
            box = await self.stats_provider.get_game_box_score(game_id)
            if box:
                player_ids: set[int] = set()
                for team_box in (box.away_team, box.home_team):
                    for p in team_box.all_players:
                        p_min = getattr(p, "minutes", "0")
                        p_dnp = getattr(p, "is_dnp", False) or str(p_min).upper() == "DNP"
                        from bot.schemas.scoreboard import _parse_boxscore_minutes_to_seconds
                        if not p_dnp and p.player_id and _parse_boxscore_minutes_to_seconds(p_min) > 0:
                            player_ids.add(p.player_id)

                for pid in player_ids:
                    try:
                        await self._refresh_player(pid)
                        synced_count += 1
                        await asyncio.sleep(1.5)  # Rate limiting 1 req / 1.5s
                    except Exception as exc:
                        incomplete = True
                        logger.debug(f"Post-game sync player {pid} error: {exc}")
        except Exception as exc:
            incomplete = True
            logger.warning(f"Error during post_game_sync for game {game_id}: {exc}")

        # Post-Game update of league team ratings (ORTG/DRTG)
        if hasattr(self.stats_provider, "refresh_league_team_ratings"):
            try:
                cache = getattr(self.stats_provider, "cache", None)
                if isinstance(cache, CacheService):
                    await cache.invalidate_prefix("stats:standings")
                await self.stats_provider.refresh_league_team_ratings()
                logger.info(f"📊 League team ratings refreshed in post_game_sync for game {game_id}.")
            except Exception as exc:
                incomplete = True
                logger.warning(f"Failed to refresh team ratings during post_game_sync: {exc}")

        logger.info(f"✅ Post-game sync completed for game {game_id}: {synced_count} players updated.")
        return 0 if incomplete else synced_count

    async def nightly_audit(self) -> None:
        """Nightly scheduled audit (07:30 MSK): update standings & pre-warm stars."""
        logger.info("🌙 Running Nightly Audit Cron (07:30 MSK)...")
        if self.sync_scheduler is not None:
            await self.sync_scheduler.nightly()
            return
        if not self.stats_provider:
            return

        try:
            # 1. Refresh Standings
            cache = getattr(self.stats_provider, "cache", None)
            if isinstance(cache, CacheService):
                await cache.invalidate_prefix("stats:standings")
            await self.stats_provider.get_standings()

            # 2. Pre-warm top 50 stars
            for star_id in TOP_50_STARS:
                try:
                    await self._refresh_player(star_id)
                    await asyncio.sleep(1.5)
                except Exception as e:
                    logger.debug(f"Pre-warm star {star_id} error: {e}")

            # 3. Pre-warm league team ratings (ORTG/DRTG)
            if hasattr(self.stats_provider, "refresh_league_team_ratings"):
                try:
                    await self.stats_provider.refresh_league_team_ratings()
                    logger.info("📊 Pre-warmed league team ratings during nightly audit.")
                except Exception as e:
                    logger.warning(f"Pre-warm team ratings error in nightly audit: {e}")

            logger.info("✅ Nightly Audit successfully completed.")
        except Exception as exc:
            logger.warning(f"Nightly audit encountered an issue: {exc}")

    async def _run_loop(self) -> None:
        """Main adaptive background loop."""
        while self.is_running:
            try:
                if self.sync_scheduler is not None:
                    await self.sync_scheduler.tick()
                else:
                    if self.stats_provider and hasattr(self.stats_provider, "invalidate_scoreboard_cache"):
                        await self.stats_provider.invalidate_scoreboard_cache()
                    await self.poll_once()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error(f"LiveDaemon background loop error: {exc}", exc_info=True)

            delay = (self.sync_scheduler.next_delay if self.sync_scheduler is not None
                     else self.get_poll_interval())
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                break

    @staticmethod
    def seconds_until_nightly_audit(now: Optional[datetime] = None) -> float:
        """Return the delay to the next 07:30 Moscow audit, including date rollover."""
        moscow = timezone(timedelta(hours=3))
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        current = current.astimezone(moscow)
        target = datetime.combine(current.date(), time(7, 30), tzinfo=moscow)
        if target <= current:
            target += timedelta(days=1)
        return (target - current).total_seconds()

    async def _run_nightly_loop(self) -> None:
        """Schedule the audit independently of the scoreboard polling interval."""
        while self.is_running:
            await asyncio.sleep(self.seconds_until_nightly_audit())
            if self.is_running:
                try:
                    await self.nightly_audit()
                except asyncio.CancelledError:
                    raise
                except Exception:
                    logger.exception("Nightly audit failed; next scheduled audit remains active")

    def start(self) -> None:
        """Start the live background daemon task."""
        if self.is_running:
            return
        self.is_running = True
        self._task = asyncio.create_task(self._run_loop())
        self._nightly_task = asyncio.create_task(self._run_nightly_loop())
        logger.info("🚀 LiveDaemon background worker started.")

    def stop(self) -> None:
        """Stop the live background daemon task."""
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
        if self._nightly_task and not self._nightly_task.done():
            self._nightly_task.cancel()
        for task in self._sync_tasks.values():
            if not task.done():
                task.cancel()
        logger.info("🛑 LiveDaemon background worker stopped.")

    async def shutdown(self) -> None:
        """Wait for all cancelled background jobs before closing database resources."""
        tasks = [self._task, self._nightly_task, *self._sync_tasks.values()]
        self.stop()
        await asyncio.gather(*(task for task in tasks if task is not None), return_exceptions=True)
        self._sync_tasks.clear()


# Global live daemon singleton
live_daemon = LiveDaemon()
