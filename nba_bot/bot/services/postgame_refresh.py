"""Durable, bounded league-wide refresh plans and recovery of missed game days."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from bot.database.models import DataSnapshot
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput


COMPETITIONS = ("Regular Season", "Playoffs", "Pre Season")


class PostGameRefreshScheduler:
    def __init__(self, local):
        self.local = local

    async def schedule(self, day: str, *, delay: int = 900):
        from bot.services.local_stats_provider import current_season, request_key
        target = date.fromisoformat(day.removeprefix("cron:"))
        year = target.year if target.month >= 7 else target.year - 1
        season = f"{year}-{(year + 1) % 100:02d}"
        start = max(target - timedelta(days=2), date(year, 7, 1))
        requests = []
        known = True
        games = {}
        target_games = {}
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            day_cursor = start
            while day_cursor <= target:
                board = await repo.latest(request_key("get_scoreboard", {"game_date": day_cursor.isoformat()}))
                if board is None or board.coverage_status != "complete":
                    known = False
                else:
                    rows = board.payload["value"]["games"]
                    games.update({row["game_id"]: row for row in rows})
                    if day_cursor == target:
                        target_games.update({row["game_id"]: row for row in rows})
                day_cursor += timedelta(days=1)
            finals = {}
            # Accepted protocol revisions are the authoritative final-phase reference.
            for gid in games:
                saved = await repo.latest(request_key("get_game_box_score", {"game_id": gid}))
                if saved and saved.game_status == "final" and saved.coverage_status == "complete":
                    finals[gid] = saved
            if known and any(row["status"] != "final" and gid not in finals
                             for gid, row in target_games.items()):
                return False
        prefixes = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}
        for competition in COMPETITIONS:
            missing = any(gid.startswith(prefixes[competition]) and row["status"] == "final"
                          and gid not in finals for gid, row in games.items())
            if not known or missing:
                requests.append(("get_player_game_batch", {"season": season, "competition": competition,
                    "date_from": start.isoformat(), "date_to": target.isoformat()}))
        regular_day = not known or any(gid.startswith(("002", "004")) for gid in target_games)
        if season == current_season() and regular_day:
            requests += [(operation, {"season": season}) for operation in
                         ("get_standings", "get_league_leaders", "get_active_player_stats", "get_active_player_advanced")]
            requests.append(("get_league_team_ratings", {"season": season, "force_refresh": False}))
        marker_key = "daily-refresh-v4:" + target.isoformat()
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            marker = await repo.latest(marker_key)
            if marker and marker.payload.get("completed"):
                return True
            scheduled = (datetime.fromisoformat(marker.payload["scheduled_at"]) if marker else
                         datetime.now(timezone.utc) + timedelta(seconds=delay))
            completed = True
            for operation, args in requests:
                key = request_key(operation, args)
                snapshot = await repo.latest(key)
                if snapshot and snapshot.coverage_status == "complete" and snapshot.fetched_at >= scheduled:
                    continue
                completed = False
                await repo.enqueue(key, operation, args, priority=20,
                                   at=max(scheduled, datetime.now(timezone.utc)),
                                   retry_failed=True, respect_retry_at=True)
            if marker is None or completed:
                await repo.publish(SnapshotInput(data_key=marker_key, kind="scheduler",
                    payload={"scheduled_at": scheduled.isoformat(), "completed": completed},
                    source="internal:scheduler", source_version="3", source_family="internal",
                    fetched_at=datetime.now(timezone.utc)))
        if self.local.notify:
            self.local.notify()
        return completed

    async def catch_up(self, today: date):
        """At most one missed day per cycle; cursor advances only on accepted results."""
        from bot.services.local_stats_provider import current_season
        season_start = date(int(current_season()[:4]), 7, 1)
        key = "player-day-cursor:" + current_season()
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            cursor = await repo.latest(key)
        day = date.fromisoformat(cursor.payload["next_day"]) if cursor else max(season_start, today - timedelta(days=3))
        if day >= today:
            return
        if await self.schedule(day.isoformat(), delay=0):
            async with self.local.session_factory() as session:
                await SyncRepository(session).publish(SnapshotInput(data_key=key, kind="scheduler",
                    payload={"next_day": (day + timedelta(days=1)).isoformat()},
                    source="internal:scheduler", source_version="3", source_family="internal",
                    fetched_at=datetime.now(timezone.utc)))
