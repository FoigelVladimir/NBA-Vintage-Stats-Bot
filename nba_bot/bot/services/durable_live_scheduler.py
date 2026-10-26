"""Local scheduling with durable final confirmation and delayed daily batches."""

import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import request_key
from bot.schemas.sync import SnapshotInput
from bot.services.base_stats_provider import StatsServiceUnavailableError
from bot.services.live_daemon import LiveFSMState
from bot.services.live_policy import (
    FINAL_CONFIRMATION_WINDOW,
    PREGAME_LEAD,
    tipoff_window_open,
)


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
        next_tipoff = None
        next_board_expiry = None
        confirming_final = False
        recovering_final = False
        for date in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            try:
                # Scheduling owns remote refreshes; local reads must not reopen FINAL jobs.
                board = await self.local.get_scoreboard(date, enqueue_refresh=False)
            except StatsServiceUnavailableError:
                missing = missing or date == day.isoformat()
                await self._refresh("get_scoreboard", {"game_date": date})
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
                first = (
                    datetime.fromisoformat(marker.payload["first_final"])
                    if marker and "first_final" in marker.payload
                    else max(
                        (g.score_fetched_at or board.fetched_at or now)
                        for g in board.games
                    )
                )
                stamp = board.fetched_at.isoformat() if board.fetched_at else None
                if (
                    count < 3
                    and stamp
                    and (not marker or marker.payload["stamp"] != stamp)
                ):
                    count += 1
                    await self._marker(
                        key,
                        {
                            "count": count,
                            "stamp": stamp,
                            "first_final": first.isoformat(),
                        },
                    )
                if marker is None and stamp is None:
                    await self._marker(
                        key,
                        {
                            "count": count,
                            "stamp": stamp,
                            "first_final": first.isoformat(),
                        },
                    )
                if count >= 3 or now > first + FINAL_CONFIRMATION_WINDOW:
                    self.daemon._final_burst_date = date
                    states = [
                        LiveFSMState.IDLE if s == LiveFSMState.FINAL_BURST else s
                        for s in states
                    ]
                else:
                    confirming_final = True
                    await self._refresh("get_scoreboard", {"game_date": date})
            elif date == day.isoformat() or state == LiveFSMState.LIVE_ACTION or not board.games:
                # Discovery of the daily schedule is sparse until the 3-minute window.
                if board.is_stale:
                    await self._refresh("get_scoreboard", {"game_date": date})
                expiry = board.fresh_until
                if expiry is not None:
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                    remaining = (expiry - now).total_seconds()
                    # A stale board waits for its queued refresh/backoff; never spin.
                    delay = max(1, remaining) if remaining > 0 else 60
                    next_board_expiry = min(next_board_expiry, delay) if next_board_expiry is not None else delay
            for game in board.games:
                phase = game.status.value
                watched = self.daemon.is_game_watched(game.game_id)
                if phase == "scheduled":
                    start = game.start_time_utc
                    if start is not None and start.tzinfo is None:
                        start = start.replace(tzinfo=timezone.utc)
                    if start is not None and start > now + PREGAME_LEAD:
                        until_window = (start - PREGAME_LEAD - now).total_seconds()
                        next_tipoff = (
                            min(next_tipoff, until_window)
                            if next_tipoff is not None
                            else until_window
                        )
                    # A persisted protocol outranks the schedule's delayed status.
                    args = {"game_id": game.game_id}
                    async with self.local.session_factory() as session:
                        snap = await SyncRepository(session).latest(
                            request_key("get_game_box_score", args)
                        )
                    if snap is not None and snap.game_status in ("live", "final"):
                        phase = snap.game_status
                    elif not tipoff_window_open(start, now):
                        continue
                    # The schedule source may remain SCHEDULED after tip-off.
                    # Check known games on NBA.com without awaiting its transition.
                    else:
                        awaiting_tipoff = True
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
                if phase == "live":
                    # An accepted protocol activates cadence even if discovery lags.
                    states.append(LiveFSMState.LIVE_ACTION)
                    await self._refresh("get_scoreboard", {"game_date": date})
                if phase == "live" and snap:
                    from bot.services.live_policy import configured_live_policy

                    due = (
                        due
                        or (now - snap.fetched_at).total_seconds()
                        >= configured_live_policy().boxscore_seconds
                    )
                if phase == "final":
                    if origin is None:
                        await self._marker(
                            "final-origin:" + game.game_id,
                            {
                                "first_final": (
                                    snap.fetched_at
                                    if snap and snap.game_status == "final"
                                    else game.score_fetched_at
                                    or board.fetched_at
                                    or now
                                ).isoformat(),
                                "accepted_protocol": bool(snap and snap.game_status == "final"),
                            },
                        )
                        first = (
                            snap.fetched_at
                            if snap and snap.game_status == "final"
                            else game.score_fetched_at or board.fetched_at or now
                        )
                    else:
                        first = datetime.fromisoformat(origin.payload["first_final"])
                    if snap and snap.game_status == "final" and origin and not origin.payload.get("accepted_protocol"):
                        first = max(first, snap.fetched_at)
                        await self._marker("final-origin:" + game.game_id, {"first_final": first.isoformat(), "accepted_protocol": True})
                    if now > first + FINAL_CONFIRMATION_WINDOW:
                        if not snap or snap.game_status != "final" or snap.coverage_status != "complete":
                            await self._refresh("get_game_box_score", args, 20)
                            recovering_final = True
                        continue
                    confirming_final = True
                    due = due or any(
                        snap and snap.fetched_at < first + timedelta(seconds=m) <= now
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
        if confirming_final:
            self.next_delay = min(60, self.next_delay)
        if recovering_final:
            self.next_delay = min(60, self.next_delay)
        if next_tipoff is not None:
            self.next_delay = max(1, min(self.next_delay, next_tipoff))
        if next_board_expiry is not None:
            self.next_delay = max(1, min(self.next_delay, next_board_expiry))
        # Wake for local coverage maintenance even with no active games. This
        # does not reopen FINAL polling; each operation still enforces its TTL.
        self.next_delay = min(300, self.next_delay)

    async def nightly(self):
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            await repo.cleanup()
        await self.coverage.tick(force=True)
        # No per-player fan-out: daily official standings and statistics are the verification lane.
        # At 07:30 MSK it is already the next calendar date in New York.
        # Audit the completed NBA date; tick still tracks games that finish late.
        day = (
            datetime.now(ZoneInfo("America/New_York")).date() - timedelta(days=1)
        ).isoformat()
        await self.schedule_daily_batch("cron:" + day, delay=0)
