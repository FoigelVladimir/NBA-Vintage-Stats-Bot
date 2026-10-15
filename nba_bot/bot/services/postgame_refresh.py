"""Durable, bounded league-wide refresh plans and recovery of missed game days."""

from datetime import date, datetime, timedelta, timezone

from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput

COMPETITIONS = ("Regular Season", "Playoffs", "Pre Season")


class PostGameRefreshScheduler:
    def __init__(self, local):
        self.local = local

    async def schedule(self, day: str, *, delay: int = 900):
        from bot.schemas.batch_validation import BatchValidationReport
        from bot.schemas.operations import current_season, request_key
        from bot.services.live_request_window import final_recovery_allowed

        target = date.fromisoformat(day.removeprefix("cron:"))
        year = target.year if target.month >= 7 else target.year - 1
        season = f"{year}-{(year + 1) % 100:02d}"
        start = max(target - timedelta(days=2), date(year, 7, 1))
        requests = []
        target_games = {}
        known = False
        data_complete = True
        now = datetime.now(timezone.utc)
        if target < now.date() - timedelta(days=3):
            key = "daily-refresh-v4:" + target.isoformat()
            async with self.local.session_factory() as session:
                repo = SyncRepository(session)
                marker = await repo.latest(key)
                if marker and marker.payload.get("completed"):
                    return True
                if (
                    marker is None
                    or marker.payload.get("reason") != "recovery_window_expired"
                ):
                    await repo.publish(
                        SnapshotInput(
                            data_key=key,
                            kind="scheduler",
                            payload={
                                "scheduled_at": now.isoformat(),
                                "completed": False,
                                "reason": "recovery_window_expired",
                            },
                            source="internal:scheduler",
                            source_version="3",
                            source_family="internal",
                            fetched_at=now,
                        )
                    )
            return False
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            day_cursor = start
            while day_cursor <= target:
                board = await repo.latest(
                    request_key("get_scoreboard", {"game_date": day_cursor.isoformat()})
                )
                if board is None or board.coverage_status != "complete":
                    requests.append(
                        ("get_scoreboard", {"game_date": day_cursor.isoformat()})
                    )
                elif day_cursor == target:
                    known = True
                    target_games = {
                        row["game_id"]: row for row in board.payload["value"]["games"]
                    }
                day_cursor += timedelta(days=1)
            finals = set()
            for gid in target_games:
                saved = await repo.latest(
                    request_key("get_game_box_score", {"game_id": gid})
                )
                if (
                    saved
                    and saved.game_status == "final"
                    and saved.coverage_status == "complete"
                ):
                    finals.add(gid)
            if known and any(
                row["status"] != "final" and gid not in finals
                for gid, row in target_games.items()
            ):
                return False
            prefixes = {"Regular Season": "002", "Playoffs": "004", "Pre Season": "001"}
            for competition in COMPETITIONS:
                missing = {
                    gid
                    for gid in target_games
                    if gid.startswith(prefixes[competition]) and gid not in finals
                }
                if not known or not missing:
                    continue
                # One day's conflict cannot poison a later day's overlapping window.
                args = {
                    "season": season,
                    "competition": competition,
                    "date_from": target.isoformat(),
                    "date_to": target.isoformat(),
                }
                batch = await repo.latest(request_key("get_player_game_batch", args))
                report = (
                    BatchValidationReport.model_validate(
                        batch.payload["batch_validation"]
                    )
                    if batch and "batch_validation" in batch.payload
                    else None
                )
                if report is None:
                    requests.append(("get_player_game_batch", args))
                    continue
                missing -= {
                    item.game_id
                    for item in report.decisions
                    if item.status == "confirmed"
                }
                if missing:
                    data_complete = False
                for gid in sorted(missing):
                    box_args = {"game_id": gid}
                    if await final_recovery_allowed(repo, box_args, now=now):
                        requests.append(("get_game_box_score", box_args))
        regular_day = known and any(
            gid.startswith(("002", "004")) for gid in target_games
        )
        if season == current_season() and regular_day:
            requests += [
                (operation, {"season": season})
                for operation in (
                    "get_standings",
                    "get_league_leaders",
                    "get_active_player_stats",
                    "get_active_player_advanced",
                )
            ]
            requests.append(
                ("get_league_team_ratings", {"season": season, "force_refresh": False})
            )
        marker_key = "daily-refresh-v4:" + target.isoformat()
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            marker = await repo.latest(marker_key)
            if marker and marker.payload.get("completed"):
                return True
            scheduled = (
                datetime.fromisoformat(marker.payload["scheduled_at"])
                if marker
                else now + timedelta(seconds=delay)
            )
            completed = known and data_complete
            for operation, args in requests:
                key = request_key(operation, args)
                snapshot = await repo.latest(key)
                if (
                    snapshot
                    and snapshot.coverage_status == "complete"
                    and (
                        snapshot.fetched_at >= scheduled
                        or (
                            operation == "get_game_box_score"
                            and snapshot.game_status == "final"
                        )
                    )
                ):
                    continue
                required = (
                    operation != "get_scoreboard"
                    or args["game_date"] == target.isoformat()
                )
                if required:
                    completed = False
                at = max(scheduled, now)
                if operation == "get_game_box_score":
                    previous_job = await repo.get_job_by_key(key)
                    if previous_job is not None:
                        at = max(
                            at,
                            previous_job.next_attempt_at.replace(tzinfo=timezone.utc),
                        )
                await repo.enqueue(
                    key,
                    operation,
                    args,
                    priority=20,
                    at=at,
                    retry_failed=True,
                    respect_retry_at=True,
                )
            if marker is None or completed:
                await repo.publish(
                    SnapshotInput(
                        data_key=marker_key,
                        kind="scheduler",
                        payload={
                            "scheduled_at": scheduled.isoformat(),
                            "completed": completed,
                        },
                        source="internal:scheduler",
                        source_version="3",
                        source_family="internal",
                        fetched_at=now,
                    )
                )
        if self.local.notify:
            self.local.notify()
        return completed

    async def catch_up(self, today: date):
        """Service yesterday plus one bounded recovery day; never skip a coverage gap."""
        from bot.schemas.operations import current_season

        season_start = date(int(current_season()[:4]), 7, 1)
        key = "player-day-cursor:" + current_season()
        async with self.local.session_factory() as session:
            repo = SyncRepository(session)
            cursor = await repo.latest(key)
        day = (
            date.fromisoformat(cursor.payload["next_day"])
            if cursor
            else max(season_start, today - timedelta(days=3))
        )
        latest = today - timedelta(days=1)
        targets = [latest] if latest >= season_start else []
        recovery_day = max(day, today - timedelta(days=3), season_start)
        if recovery_day < latest:
            targets.append(recovery_day)
        for target in targets:
            if await self.schedule(target.isoformat(), delay=0) and target == day:
                async with self.local.session_factory() as session:
                    await SyncRepository(session).publish(
                        SnapshotInput(
                            data_key=key,
                            kind="scheduler",
                            payload={"next_day": (day + timedelta(days=1)).isoformat()},
                            source="internal:scheduler",
                            source_version="3",
                            source_family="internal",
                            fetched_at=datetime.now(timezone.utc),
                        )
                    )
