"""Route canonical refreshes around a persisted CDN pause without bypassing backoff."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from bot.database.models import SyncJob
from bot.services.live_policy import CDN_OPERATIONS


class LiveRefreshRouter:
    async def enqueue(self, repository, operation: str, arguments: dict, *,
                      priority: int, retry_failed: bool = True,
                      respect_retry_at: bool = True) -> int | None:
        from bot.schemas.operations import request_key

        key = request_key(operation, arguments)
        from bot.services.live_request_window import live_request_allowed, final_recovery_allowed

        recovery = (operation.removesuffix("_fallback") == "get_game_box_score"
                    and await final_recovery_allowed(repository, arguments))
        if not recovery and not await live_request_allowed(repository, operation, arguments):
            return await repository.session.scalar(select(SyncJob.id).where(SyncJob.data_key == key))
        at = None
        canonical = operation.removesuffix("_fallback")
        if canonical in CDN_OPERATIONS:
            from bot.services.live_policy import configured_live_policy
            snapshot = await repository.latest(request_key(canonical, arguments))
            if snapshot is not None:
                policy = configured_live_policy()
                interval = policy.scoreboard_seconds if canonical == "get_scoreboard" else policy.boxscore_seconds
                at = max(datetime.now(timezone.utc), snapshot.fetched_at + timedelta(seconds=interval))
        if recovery:
            previous_job = await repository.session.scalar(select(SyncJob).where(SyncJob.data_key == key))
            if previous_job is not None and previous_job.state in ("pending", "running"):
                return previous_job.id
            if previous_job is not None:
                at = max(at or datetime.now(timezone.utc), previous_job.updated_at.replace(tzinfo=timezone.utc) + timedelta(minutes=5))
        if operation in CDN_OPERATIONS:
            job = await repository.session.scalar(select(SyncJob).where(SyncJob.data_key == key))
            from bot.config import config
            if (config.live_source_mode == "cdn_primary" and job is not None
                    and job.last_error in ("SourceBackpressure", "source_http_403", "source_http_429")
                    and job.next_attempt_at.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)):
                operation += "_fallback"
                key = request_key(operation, arguments)
            respect_retry_at = True  # A click is not permission to bypass HTTP backoff.
        return await repository.enqueue(key, operation, arguments, priority=priority, at=at,
                                        retry_failed=retry_failed, respect_retry_at=respect_retry_at)
