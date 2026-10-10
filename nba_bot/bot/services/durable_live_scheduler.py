"""Local-only scheduling. All source work is durable and survives process restarts."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import time

from sqlalchemy import select

from bot.database.models import DataSnapshot, Player, Team
from bot.database.repositories.sync import SyncRepository
from bot.services.local_stats_provider import current_season, request_key
from bot.services.base_stats_provider import StatsServiceUnavailableError


class DurableLiveScheduler:
    def __init__(self, local, daemon):
        self.local = local
        self.daemon = daemon

    async def tick(self):
        cutoff = time.time() - 180
        self.daemon.active_watched_games = {
            key: stamp for key, stamp in self.daemon.active_watched_games.items() if stamp >= cutoff
        }
        day = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        # Across midnight ET, yesterday can still have LIVE or unreconciled FINAL games.
        previous = (datetime.fromisoformat(day) - timedelta(days=1)).strftime("%Y-%m-%d")
        for date in (day, previous):
            try:
                board = await self.local.get_scoreboard(date)
            except StatsServiceUnavailableError:
                continue
            if date == day:
                self.daemon.state = self.daemon.compute_next_state(board)
            for game in board.games:
                phase = game.status.value
                if phase not in ("live", "final"):
                    continue
                args = {"game_id": game.game_id}
                async with self.local.session_factory() as session:
                    key = request_key("get_game_box_score", args)
                    snap = await SyncRepository(session).latest(key)
                    first_final = await session.scalar(select(DataSnapshot.fetched_at).where(
                        DataSnapshot.data_key == key, DataSnapshot.accepted.is_(True),
                        DataSnapshot.game_status == "final").order_by(DataSnapshot.fetched_at).limit(1))
                    origin = await SyncRepository(session).latest("final-origin:" + game.game_id)
                    if origin is not None:
                        first_final = datetime.fromisoformat(origin.payload["first_final"])
                    elif first_final is not None:
                        # Retention removes old protocols; keep the scheduling origin stable.
                        from bot.schemas.sync import SnapshotInput
                        await SyncRepository(session).publish(SnapshotInput(
                            data_key="final-origin:" + game.game_id, kind="scheduler",
                            payload={"first_final": first_final.isoformat()},
                            source="internal:scheduler", source_version="1", source_family="internal",
                            fetched_at=datetime.now(timezone.utc)))
                now = datetime.now(timezone.utc)
                interval = 30 if self.daemon.is_game_watched(game.game_id) else 60
                due = snap is None or (phase == "live" and (now - snap.fetched_at).total_seconds() >= interval)
                if phase == "final":
                    due = due or snap.game_status != "final"
                    if first_final is not None and snap is not None:
                        first = first_final.replace(tzinfo=timezone.utc)
                        deadlines = [first + timedelta(minutes=m) for m in (1, 3, 10, 30)]
                        due = due or any(snap.fetched_at < deadline <= now for deadline in deadlines)
                        due = due or (now - snap.fetched_at).total_seconds() >= 86400
                if due:
                    await self.local.refresh("get_game_box_score", args,
                        priority=100 if self.daemon.is_game_watched(game.game_id) else 90)
                if phase == "final" and snap is not None and snap.game_status == "final" and not game.game_id.startswith("001"):
                    await self._enqueue_participants(snap)
            if date == previous and any(g.status.value == "live" for g in board.games):
                await self.local.refresh("get_scoreboard", {"game_date": previous}, priority=100)

    async def _enqueue_participants(self, snapshot):
        # Completion is deduplicated durably by the version of the final protocol.
        marker = "participants:" + snapshot.payload["value"]["game_id"]
        async with self.local.session_factory() as session:
            previous = await SyncRepository(session).latest(marker)
            if previous is not None and previous.payload["snapshot_id"] == snapshot.snapshot_id:
                return
        value = snapshot.payload["value"]
        player_ids = {p["player_id"] for team in (value["home_team"], value["away_team"])
            for p in team.get("all_players", []) if not p.get("is_dnp")}
        for pid in player_ids:
            for operation in ("get_career_stats", "get_current_season_stats", "get_advanced_stats"):
                await self.local.refresh(operation, {"player_id": pid}, priority=30)
            await self.local.refresh("get_game_log", {"player_id": pid, "limit": 100,
                "season": current_season(), "season_type": "Playoffs" if value["game_id"].startswith("004") else "Regular Season"}, priority=30)
        await self.local.refresh("get_standings", {"season": current_season()}, priority=30)
        await self.local.refresh("get_league_team_ratings", {"season": current_season(),
            "force_refresh": False}, priority=30)
        from bot.schemas.sync import SnapshotInput
        async with self.local.session_factory() as session:
            await SyncRepository(session).publish(SnapshotInput(data_key=marker, kind="scheduler",
                payload={"snapshot_id": snapshot.snapshot_id}, source="internal:scheduler",
                source_version="1", source_family="internal", fetched_at=datetime.now(timezone.utc)))

    async def nightly(self):
        season = current_season()
        async with self.local.session_factory() as session:
            player_ids = list(await session.scalars(select(Player.id).where(Player.is_active.is_(True))))
            team_ids = list(await session.scalars(select(Team.id)))
            await SyncRepository(session).cleanup()
            final_keys = list(await session.scalars(select(DataSnapshot.data_key).where(
                DataSnapshot.accepted.is_(True), DataSnapshot.game_status == "final",
                DataSnapshot.kind == "get_game_box_score").distinct()))
        # Daily correction also covers finals older than yesterday's scoreboard.
        import json
        for key in final_keys:
            arguments = json.loads(key.split(":", 2)[2])
            await self.local.refresh("get_game_box_score", arguments, priority=20, retry_failed=True)
        for pid in player_ids:
            for operation in ("get_player_bio", "get_current_season_stats", "get_career_stats", "get_advanced_stats"):
                await self.local.refresh(operation, {"player_id": pid}, priority=10, retry_failed=True)
            await self.local.refresh("get_game_log", {"player_id": pid, "limit": 100,
                "season": season, "season_type": "Regular Season"}, priority=10, retry_failed=True)
        for tid in team_ids:
            await self.local.refresh("get_team_roster", {"team_id": tid, "season": season}, priority=10, retry_failed=True)
        await self.local.refresh("get_standings", {"season": season}, priority=20, retry_failed=True)
        await self.local.refresh("get_league_team_ratings", {"season": season, "force_refresh": False}, priority=20, retry_failed=True)
