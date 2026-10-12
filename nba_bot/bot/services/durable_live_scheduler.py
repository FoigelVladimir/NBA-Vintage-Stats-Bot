"""Local scheduling with durable final confirmation and delayed daily batches."""

import json
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from bot.database.models import DataSnapshot
from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import current_season, request_key
from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.live_daemon import LiveFSMState


class DurableLiveScheduler:
    def __init__(self, local, daemon):
        self.local, self.daemon = local, daemon
        self.next_delay = 5
        from bot.services.postgame_refresh import PostGameRefreshScheduler

        self.postgame = PostGameRefreshScheduler(local)
        from bot.services.coverage_schedule import DailyCoverageScheduler

        self.coverage = DailyCoverageScheduler(local)

    async def _refresh(self, operation, arguments, priority=100):
        await self.local.refresh(
            operation,
            arguments,
            priority=priority,
            retry_failed=True,
            respect_retry_at=True,
        )

    async def _marker(self, key, payload):
        async with self.local.session_factory() as session:
            await SyncRepository(session).publish(
                SnapshotInput(
                    data_key=key,
                    kind="scheduler",
                    payload=payload,
                    source="internal:scheduler",
                    source_version="2",
                    source_family="internal",
                    fetched_at=datetime.now(timezone.utc),
                )
            )

    async def schedule_daily_batch(self, day, *, delay=900):
        return await self.postgame.schedule(day, delay=delay)

    async def tick(self):
        now = datetime.now(timezone.utc)
        cutoff = time.time() - 180
        self.daemon.active_watched_games = {
            gid: stamp
            for gid, stamp in self.daemon.active_watched_games.items()
            if stamp >= cutoff
        }
        day = datetime.now(ZoneInfo("America/New_York")).date()
        await self.postgame.catch_up(day)
        await self.coverage.tick()
        states = []
        missing = False
        awaiting_tipoff = False
        for date in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            try:
                board = await self.local.get_scoreboard(date)
            except StatsServiceUnavailableError:
                missing = missing or date == day.isoformat()
                continue
            state = self.daemon.compute_next_state(board)
            if date == day.isoformat() or state == LiveFSMState.LIVE_ACTION:
                states.append(state)
            if board.games and all(g.status.value == "final" for g in board.games):
                await self.schedule_daily_batch(date)
                key = "final-board:" + date
                async with self.local.session_factory() as session:
                    marker = await SyncRepository(session).latest(key)
                count = marker.payload["count"] if marker else 0
                stamp = board.fetched_at.isoformat() if board.fetched_at else None
                if (
                    count < 3
                    and stamp
                    and (not marker or marker.payload["stamp"] != stamp)
                ):
                    count += 1
                    await self._marker(key, {"count": count, "stamp": stamp})
                if count >= 3:
                    self.daemon._final_burst_date = date
                    states = [
                        LiveFSMState.IDLE if s == LiveFSMState.FINAL_BURST else s
                        for s in states
                    ]
            for game in board.games:
                phase = game.status.value
                watched = self.daemon.is_game_watched(game.game_id)
                if phase == "scheduled":
                    start = game.start_time_utc
                    if start is not None and start.tzinfo is None:
                        start = start.replace(tzinfo=timezone.utc)
                    if start is not None and not (
                        now - timedelta(hours=8) <= start <= now + timedelta(minutes=15)
                    ):
                        continue
                    awaiting_tipoff = True
                    # The schedule source may remain SCHEDULED after tip-off.
                    # Check known games on NBA.com without awaiting its transition.
                    args = {"game_id": game.game_id}
                    async with self.local.session_factory() as session:
                        snap = await SyncRepository(session).latest(
                            request_key("get_game_box_score", args)
                        )
                    if snap is not None and snap.game_status in ("live", "final"):
                        phase = snap.game_status
                    else:
                        if (
                            snap is None
                            or snap.fresh_until is None
                            or snap.fresh_until <= now
                        ):
                            await self._refresh(
                                "get_game_box_score", args, 100 if watched else 90
                            )
                        continue
                if phase not in ("live", "final"):
                    continue
                args = {"game_id": game.game_id}
                async with self.local.session_factory() as session:
                    repo = SyncRepository(session)
                    snap = await repo.latest(request_key("get_game_box_score", args))
                    origin = await repo.latest("final-origin:" + game.game_id)
                if snap is not None and snap.game_status == "final":
                    phase = "final"
                due = snap is None or snap.game_status != phase
                if phase == "live" and snap:
                    from bot.services.live_policy import configured_live_policy

                    due = (
                        due
                        or (now - snap.fetched_at).total_seconds()
                        >= configured_live_policy().boxscore_seconds
                    )
                if phase == "final" and snap and snap.game_status == "final":
                    if origin is None:
                        await self._marker(
                            "final-origin:" + game.game_id,
                            {"first_final": snap.fetched_at.isoformat()},
                        )
                        first = snap.fetched_at
                    else:
                        first = datetime.fromisoformat(origin.payload["first_final"])
                    due = due or any(
                        snap.fetched_at < first + timedelta(seconds=m) <= now
                        for m in (60, 120, 180)
                    )
                # Schedule ahead; the router enforces cadence and source backoff.
                if due or phase == "live":
                    await self._refresh(
                        "get_game_box_score", args, 100 if watched else 90
                    )
            if date != day.isoformat() and state == LiveFSMState.LIVE_ACTION:
                await self._refresh("get_scoreboard", {"game_date": date})
        order = [
            LiveFSMState.LIVE_ACTION,
            LiveFSMState.FINAL_BURST,
            LiveFSMState.PRE_GAME,
            LiveFSMState.IDLE,
        ]
        self.daemon.state = next((s for s in order if s in states), LiveFSMState.IDLE)
        self.next_delay = (
            min(60, self.daemon.get_poll_interval())
            if missing
            else self.daemon.get_poll_interval()
        )
        if awaiting_tipoff:
            self.next_delay = min(60, self.next_delay)

    async def nightly(self):
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            await repo.cleanup()
            recent = datetime.now(timezone.utc) - timedelta(days=3)
            snapshots = list(
                await session.scalars(
                    select(DataSnapshot).where(
                        DataSnapshot.accepted.is_(True),
                        DataSnapshot.game_status == "final",
                        DataSnapshot.kind == "get_game_box_score",
                        DataSnapshot.fetched_at >= recent.replace(tzinfo=None),
                    )
                )
            )
            keys = {
                snapshot.data_key
                for snapshot in snapshots
                if snapshot.payload["value"].get("game_date", "")[:10]
                >= recent.date().isoformat()
            }
        for key in keys:
            args = json.loads(key.split(":", 2)[2])
            if args["game_id"][3:5] == current_season()[2:4]:
                await self._refresh("get_game_box_score", args, 10)
        await self.coverage.tick(force=True)
        # No per-player fan-out: daily official standings/leaders are the verification lane.
        # At 07:30 MSK it is already the next calendar date in New York.
        # Audit the completed NBA date; tick still tracks games that finish late.
        day = (
            datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)
        ).isoformat()
        await self.schedule_daily_batch("cron:" + day, delay=0)
