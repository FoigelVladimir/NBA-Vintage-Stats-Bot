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

from bot.schemas.scoreboard import GameStatus, ScoreboardDTO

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
    PRE_GAME = "PRE_GAME"        # First game < 2h away (poll every 300s)
    LIVE_ACTION = "LIVE_ACTION"  # At least one game LIVE (poll every 20s)
    FINAL_BURST = "FINAL_BURST"  # All games just finished (final fetch, ttl=None)


class LiveDaemon:
    """Adaptive polling FSM and interest-driven Live Daemon."""

    def __init__(self, stats_provider=None) -> None:
        self.stats_provider = stats_provider
        self.state: LiveFSMState = LiveFSMState.IDLE
        self.active_watched_games: dict[str, float] = {}  # game_id -> last_viewed_epoch
        self.last_poll_time: Optional[float] = None
        self.is_running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._synced_games: set[str] = set()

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
        soonest_upcoming_mins = 9999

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

        if has_live:
            return LiveFSMState.LIVE_ACTION

        if all_final:
            return LiveFSMState.FINAL_BURST

        if has_upcoming:
            return LiveFSMState.PRE_GAME

        return LiveFSMState.IDLE

    def get_poll_interval(self, state: Optional[LiveFSMState] = None) -> int:
        """Return poll interval in seconds for the given FSM state."""
        target = state or self.state
        if target == LiveFSMState.LIVE_ACTION:
            return 20
        elif target == LiveFSMState.PRE_GAME:
            return 300
        elif target == LiveFSMState.FINAL_BURST:
            return 60
        return 3600

    async def poll_once(self, target_date: Optional[str] = None) -> Optional[ScoreboardDTO]:
        """Execute a single adaptive polling cycle with zero user wait."""
        if not self.stats_provider:
            return None

        try:
            sb: ScoreboardDTO = await self.stats_provider.get_scoreboard(target_date)
            new_state = self.compute_next_state(sb)
            self.state = new_state
            self.last_poll_time = time_module.time()

            # Interest-driven traditional box score fetching for actively watched games
            if sb and sb.games:
                for g in sb.games:
                    if self.is_game_watched(g.game_id):
                        if hasattr(self.stats_provider, "get_box_score"):
                            try:
                                await self.stats_provider.get_box_score(g.game_id)
                            except Exception as exc:
                                logger.debug(f"Interest-driven box score fetch skipped: {exc}")

                    # Post-Game Sync trigger
                    status_val = getattr(g.status, "value", str(g.status)).lower()
                    if status_val == "final" and g.game_id not in self._synced_games:
                        self._synced_games.add(g.game_id)
                        # Zero data pollution guard: Preseason games (prefix '001') do NOT trigger post_game_sync of career regular season stats
                        if not g.game_id.startswith("001"):
                            asyncio.create_task(self.post_game_sync(g.game_id))

            return sb
        except Exception as exc:
            logger.warning(f"LiveDaemon poll_once warning: {exc}")
            return None

    async def post_game_sync(self, game_id: str) -> int:
        """Post-game sync: background update of player career stats for participants."""
        if not game_id or game_id.startswith("001"):
            logger.info(f"Skipping post_game_sync for preseason game {game_id}")
            return 0

        logger.info(f"🔄 Post-game sync triggered for game {game_id}")
        if not self.stats_provider or not hasattr(self.stats_provider, "get_box_score"):
            return 0

        synced_count = 0
        try:
            box = await self.stats_provider.get_box_score(game_id)
            if box:
                player_ids: list[int] = []
                for team_box in (box.away_team, box.home_team):
                    for p in team_box.all_players:
                        p_min = getattr(p, "minutes", "0")
                        p_dnp = getattr(p, "is_dnp", False) or str(p_min).upper() == "DNP"
                        if not p_dnp and p.player_id:
                            player_ids.append(p.player_id)

                for pid in player_ids:
                    try:
                        if hasattr(self.stats_provider, "get_player_career"):
                            await self.stats_provider.get_player_career(pid)
                            synced_count += 1
                            await asyncio.sleep(1.5)  # Rate limiting 1 req / 1.5s
                    except Exception as exc:
                        logger.debug(f"Post-game sync player {pid} error: {exc}")
        except Exception as exc:
            logger.warning(f"Error during post_game_sync for game {game_id}: {exc}")

        # Post-Game update of league team ratings (ORTG/DRTG)
        if hasattr(self.stats_provider, "refresh_league_team_ratings"):
            try:
                await self.stats_provider.refresh_league_team_ratings()
                logger.info(f"📊 League team ratings refreshed in post_game_sync for game {game_id}.")
            except Exception as exc:
                logger.warning(f"Failed to refresh team ratings during post_game_sync: {exc}")

        logger.info(f"✅ Post-game sync completed for game {game_id}: {synced_count} players updated.")
        return synced_count

    async def nightly_audit(self) -> None:
        """Nightly scheduled audit (09:30 MSK): update standings & pre-warm stars."""
        logger.info("🌙 Running Nightly Audit Cron (09:30 MSK)...")
        if not self.stats_provider:
            return

        try:
            # 1. Refresh Standings
            if hasattr(self.stats_provider, "get_standings"):
                await self.stats_provider.get_standings()

            # 2. Pre-warm top 50 stars
            if hasattr(self.stats_provider, "get_player_career"):
                for star_id in TOP_50_STARS:
                    try:
                        await self.stats_provider.get_player_career(star_id)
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
                await self.poll_once()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error(f"LiveDaemon background loop error: {exc}", exc_info=True)

            delay = self.get_poll_interval()
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                break

    def start(self) -> None:
        """Start the live background daemon task."""
        if self.is_running:
            return
        self.is_running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("🚀 LiveDaemon background worker started.")

    def stop(self) -> None:
        """Stop the live background daemon task."""
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()
        logger.info("🛑 LiveDaemon background worker stopped.")


# Global live daemon singleton
live_daemon = LiveDaemon()
