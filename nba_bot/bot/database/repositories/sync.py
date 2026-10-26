"""Persistent observations and a leased refresh queue, using the single writer."""
import asyncio
import hashlib
import json
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from weakref import WeakKeyDictionary

from sqlalchemy import (
    and_,
    bindparam,
    delete,
    exists,
    func,
    or_,
    select,
    true,
    union,
    update,
)
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from bot.database.models import (
    DataSnapshot,
    LivePlayerGame,
    PlayerGameLogRecord,
    PlayerStatusEvidence,
    SourceIssue,
    SyncJob,
)
from bot.database.write_operations import write_transaction
from bot.domain.publication import (
    rejection_reason,
    retain_scoreboard_start_times,
)
from bot.schemas.scoreboard_projection import GameScoreObservation, GameScoreProjection
from bot.schemas.sync import ClaimedJob, RetentionPolicy, SnapshotInput, StoredSnapshot

# One application engine owns one writer. Identical UI refreshes share the
# pending mutation, rather than filling that writer with duplicate callbacks.
_enqueue_tasks = WeakKeyDictionary()


def utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timezone-aware time required")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)




def snapshot_dto(row: DataSnapshot) -> StoredSnapshot:
    return StoredSnapshot(
        snapshot_id=row.id, data_key=row.data_key, kind=row.kind, payload=row.payload,
        source=row.source, source_version=row.source_version, source_family=row.source_family,
        fetched_at=row.fetched_at.replace(tzinfo=timezone.utc),
        fresh_until=row.fresh_until.replace(tzinfo=timezone.utc) if row.fresh_until else None,
        coverage_status=row.coverage_status, verification_status=row.verification_status,
        known_fields=frozenset(row.known_fields), game_status=row.game_status,
        content_sha256=row.content_sha256,
    )




def unblocked() -> ColumnElement[bool]:
    return ~exists(select(SourceIssue.id).where(
        SourceIssue.blocks_publication.is_(True),
        SourceIssue.source == DataSnapshot.source,
        or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == DataSnapshot.data_key),
    ))


# Reuse statement structure and its SQLAlchemy cache key, never database rows.
# Arguments stay execution-time parameters and quarantine is checked on each read.
_LATEST_SNAPSHOT = select(DataSnapshot).where(
    DataSnapshot.data_key == bindparam("read_data_key"),
    DataSnapshot.accepted.is_(True), unblocked(),
).order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(1)
_PINNED_SNAPSHOT = _LATEST_SNAPSHOT.where(
    DataSnapshot.id == bindparam("read_snapshot_id"))
_RANKED_SNAPSHOT_IDS = select(
    DataSnapshot.id,
    func.row_number().over(
        partition_by=DataSnapshot.data_key,
        order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()),
    ).label("snapshot_rank"),
).where(
    DataSnapshot.data_key.in_(bindparam("read_data_keys", expanding=True)),
    DataSnapshot.accepted.is_(True), unblocked(),
).subquery()
_LATEST_SNAPSHOTS = select(DataSnapshot).join(
    _RANKED_SNAPSHOT_IDS, DataSnapshot.id == _RANKED_SNAPSHOT_IDS.c.id,
).where(_RANKED_SNAPSHOT_IDS.c.snapshot_rank == 1)
_SCORE_PAYLOAD = func.json_remove(
    func.json_extract(DataSnapshot.payload, "$.value"),
    "$.home_team.all_players", "$.home_team.starters", "$.home_team.bench",
    "$.away_team.all_players", "$.away_team.starters", "$.away_team.bench",
)
_LATEST_WEB_SCORES = select(
    DataSnapshot.id, DataSnapshot.data_key, DataSnapshot.content_sha256,
    DataSnapshot.fetched_at, DataSnapshot.fresh_until, _SCORE_PAYLOAD.label("score_payload"),
).join(
    _RANKED_SNAPSHOT_IDS, DataSnapshot.id == _RANKED_SNAPSHOT_IDS.c.id,
).where(
    _RANKED_SNAPSHOT_IDS.c.snapshot_rank == 1,
    # Filter AFTER ranking: a newer accepted non-web source must not expose an
    # older web observation that the ordinary latest() read would not return.
    DataSnapshot.source_version == "stats-web-v3",
)
_SCOREBOARD_GAMES = func.json_each(
    DataSnapshot.payload, "$.value.games").table_valued("value").alias("game")
_SCOREBOARD_FOR_GAME = select(DataSnapshot).join(_SCOREBOARD_GAMES, true()).where(
    DataSnapshot.kind == "get_scoreboard", DataSnapshot.accepted.is_(True), unblocked(),
    func.json_extract(_SCOREBOARD_GAMES.c.value, "$.game_id") == bindparam("read_game_id"),
).order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(1)
_JOB_BY_KEY = select(SyncJob).where(SyncJob.data_key == bindparam("read_job_key"))
_JOB_BY_ID = select(SyncJob).where(SyncJob.id == bindparam("read_job_id"))
_PENDING_JOB_BY_KEY = _JOB_BY_KEY.execution_options(populate_existing=True)


class SyncRepository:
    def __init__(self, session: AsyncSession, policy: RetentionPolicy | None = None,
                 *, max_pending_jobs: int = 5000):
        self.session = session
        self.policy = policy or RetentionPolicy()
        if max_pending_jobs < 1:
            raise ValueError("positive queue capacity required")
        self.max_pending_jobs = max_pending_jobs

    async def scoreboard_for_game(self, game_id: str) -> StoredSnapshot | None:
        """Resolve the NBA date from accepted local sporting facts, including old buttons."""
        row = await self.session.scalar(_SCOREBOARD_FOR_GAME, {"read_game_id": game_id})
        return snapshot_dto(row) if row is not None else None

    async def latest(self, data_key: str, snapshot_id: int | None = None) -> StoredSnapshot | None:
        query = _LATEST_SNAPSHOT
        parameters: dict[str, object] = {"read_data_key": data_key}
        if snapshot_id is not None:
            query = _PINNED_SNAPSHOT
            parameters["read_snapshot_id"] = snapshot_id
        row = (await self.session.execute(query, parameters)).scalar_one_or_none()
        return snapshot_dto(row) if row else None

    async def latest_many(self, data_keys: list[str]) -> dict[str, StoredSnapshot]:
        """Read accepted, unblocked observations together, without retaining results.

        A normal NBA board fits in one query. Larger callers use bounded chunks
        so this method also works with older SQLite parameter limits.
        """
        keys = list(dict.fromkeys(data_keys))
        snapshots = {}
        for offset in range(0, len(keys), 256):
            result = await self.session.execute(
                _LATEST_SNAPSHOTS, {"read_data_keys": keys[offset:offset + 256]},
            )
            for row in result.scalars():
                snapshots[row.data_key] = snapshot_dto(row)
        return snapshots

    async def scoreboard_overlays(self, data_keys: list[str]) -> dict[str, GameScoreObservation]:
        """Read score-only projections without loading player rows or known_fields.

        Original observations, hashes and completeness evidence stay in storage.
        Acceptance and source quarantine are checked on every batch read.
        """
        keys = list(dict.fromkeys(data_keys))
        result = {}
        for offset in range(0, len(keys), 256):
            rows = await self.session.execute(
                _LATEST_WEB_SCORES, {"read_data_keys": keys[offset:offset + 256]},
            )
            for row in rows:
                result[row.data_key] = GameScoreObservation(
                    score=GameScoreProjection.model_validate_json(row.score_payload),
                    snapshot_id=row.id, source_sha256=row.content_sha256,
                    fetched_at=row.fetched_at.replace(tzinfo=timezone.utc),
                    fresh_until=row.fresh_until.replace(tzinfo=timezone.utc) if row.fresh_until else None,
                )
        return result

    async def get_job_by_id(self, job_id: int) -> SyncJob | None:
        return await self.session.scalar(_JOB_BY_ID, {"read_job_id": job_id})

    async def regular_final_records(self, season: str) -> list:
        """Minimal latest accepted FINAL facts; no player bodies or source requests."""
        year = int(season[:4])
        value = DataSnapshot.payload["value"]
        ranked = select(
            DataSnapshot.id,
            func.row_number().over(
                partition_by=DataSnapshot.data_key,
                order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()),
            ).label("rank"),
        ).where(
            DataSnapshot.kind == "get_game_box_score",
            DataSnapshot.accepted.is_(True),
            DataSnapshot.coverage_status == "complete",
            DataSnapshot.game_status == "final",
            value["game_id"].as_string().like("002%"),
            value["game_date"].as_string() >= f"{year}-07-01",
            value["game_date"].as_string() < f"{year + 1}-07-01",
            unblocked(),
        ).subquery()
        result = await self.session.execute(select(
            value["home_team"]["team_id"].as_integer(),
            value["away_team"]["team_id"].as_integer(),
            value["home_team"]["total_score"].as_integer(),
            value["away_team"]["total_score"].as_integer(),
            DataSnapshot.fetched_at,
        ).join(ranked, DataSnapshot.id == ranked.c.id).where(ranked.c.rank == 1))
        return list(result.all())

    async def get_job_by_key(self, data_key: str) -> SyncJob | None:
        return await self.session.scalar(_JOB_BY_KEY, {"read_job_key": data_key})

    async def publish(
        self,
        observation: SnapshotInput,
        *,
        job: ClaimedJob | None = None,
        projector: Callable[[AsyncSession, SnapshotInput, int, str], Awaitable[None]]
        | None = None,
        prepare: Callable[[AsyncSession, SnapshotInput], Awaitable[SnapshotInput]]
        | None = None,
    ) -> tuple[int, bool, str | None]:
        """Keep immutable evidence; an older/less complete/disputed result cannot publish."""
        body = json.dumps(observation.payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
        if len(body.encode("utf-8")) > self.policy.max_payload_bytes:
            raise ValueError("snapshot payload exceeds bounded storage policy")
        original_observation = observation
        if observation.kind == "get_player_game_batch" and "batch_validation" in observation.payload and prepare is None:
            raise ValueError("batch report requires transactional application validation")
        result = []

        async def operation(session):
            observation = original_observation
            if job is not None:
                owned = await session.scalar(select(SyncJob.id).where(
                    SyncJob.id == job.job_id, SyncJob.state == "running",
                    SyncJob.lease_owner == job.lease_owner, SyncJob.attempts == job.attempts,
                    SyncJob.lease_until > utc_naive(now_utc()),
                ))
                if owned is None:
                    result.append((0, False, "lease_lost"))
                    return
            if prepare is not None:
                observation = await prepare(session, observation)
            blocked = (await session.execute(select(SourceIssue.id).where(
                SourceIssue.blocks_publication.is_(True),
                SourceIssue.source == observation.source,
                or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == observation.data_key),
            ).limit(1))).scalar_one_or_none()
            previous = await SyncRepository(session, self.policy).latest(observation.data_key)
            observation = retain_scoreboard_start_times(observation, previous)
            from bot.domain.boxscore_identity import attest_roster_id_changes
            observation = attest_roster_id_changes(observation, previous)
            confirmation = None
            from bot.domain.final_roster_correction import final_roster_corrections
            corrections = []
            if (observation.kind == "get_game_box_score" and observation.game_status == "final"
                    and rejection_reason(observation, previous) == "lost_known_fields"):
                # Bounded local evidence lookup; no network and no extra transaction.
                candidates = await session.scalars(select(DataSnapshot).where(
                    DataSnapshot.data_key == observation.data_key,
                    DataSnapshot.game_status == "final",
                    DataSnapshot.fetched_at <= utc_naive(observation.fetched_at - timedelta(seconds=60)),
                    DataSnapshot.fetched_at >= utc_naive(observation.fetched_at - timedelta(days=1)),
                ).order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(3))
                for candidate in candidates:
                    proposed = snapshot_dto(candidate)
                    corrections = final_roster_corrections(observation, previous, proposed)
                    if corrections:
                        confirmation = proposed
                        break
                if corrections and previous and confirmation:
                    observation = observation.model_copy(update={"payload": {
                        **observation.payload,
                        "final_roster_correction": {
                            "basis": "repeated_official_final_conserved_minutes_and_points",
                            "previous_snapshot_id": previous.snapshot_id,
                            "previous_sha256": previous.content_sha256,
                            "confirmation_snapshot_id": confirmation.snapshot_id,
                            "confirmation_sha256": confirmation.content_sha256,
                            "removed_rows": corrections,
                        },
                    }})
            effective_body = json.dumps(observation.payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
            if len(effective_body.encode('utf-8')) > self.policy.max_payload_bytes:
                raise ValueError('merged snapshot exceeds bounded storage policy')
            effective_digest = hashlib.sha256(effective_body.encode('utf-8')).hexdigest()
            reason = rejection_reason(observation, previous, blocked=blocked is not None,
                                      final_confirmation=confirmation)
            row = DataSnapshot(
                data_key=observation.data_key, kind=observation.kind, payload=observation.payload,
                source=observation.source, source_version=observation.source_version,
                source_family=observation.source_family, content_sha256=effective_digest,
                fetched_at=utc_naive(observation.fetched_at),
                fresh_until=utc_naive(observation.fresh_until) if observation.fresh_until else None,
                coverage_status=observation.coverage_status,
                verification_status=observation.verification_status,
                known_fields=sorted(observation.known_fields), game_status=observation.game_status,
                accepted=reason is None, rejection_reason=reason,
            )
            session.add(row)
            await session.flush()
            if row.accepted:
                if projector is None:
                    from bot.database.projections.accepted import (
                        apply_accepted_snapshot,
                    )

                    await apply_accepted_snapshot(
                        session, observation, row.id, effective_digest
                    )
                else:
                    await projector(session, observation, row.id, effective_digest)
            result.append((row.id, row.accepted, reason))

        await write_transaction(self.session, operation)
        return result[0]

    async def quarantine(self, *, issue_key: str, source: str, source_sha256: str,
                         evidence: dict, data_key: str | None = None) -> None:
        """Evidence is append-only: reusing an issue key cannot silently change its scope."""
        if len(source_sha256) != 64 or any(c not in "0123456789abcdef" for c in source_sha256):
            raise ValueError("pinned SHA-256 required for exclusion evidence")

        async def operation(session):
            existing = (await session.execute(select(SourceIssue).where(
                SourceIssue.issue_key == issue_key,
            ))).scalar_one_or_none()
            if existing:
                if (existing.source, existing.source_sha256, existing.data_key, existing.evidence) != (
                    source, source_sha256, data_key, evidence,
                ):
                    raise ValueError("conflicting quarantine evidence")
                return
            session.add(SourceIssue(issue_key=issue_key, source=source,
                source_sha256=source_sha256, data_key=data_key, evidence=evidence,
                blocks_publication=True, status="disputed", recorded_at=utc_naive(now_utc())))

        await write_transaction(self.session, operation)

    async def enqueue(self, data_key: str, operation: str, arguments: dict, *,
                      priority: int = 10, at: datetime | None = None,
                      retry_failed: bool = False, respect_retry_at: bool = False) -> int:
        if not data_key or len(data_key) > 300 or not operation or len(operation) > 80:
            raise ValueError("invalid job key or operation")
        if not 0 <= priority <= 100:
            raise ValueError("priority must be between 0 and 100")
        encoded = json.dumps(arguments, sort_keys=True, allow_nan=False)
        if len(encoded.encode("utf-8")) > 8192:
            raise ValueError("job arguments exceed limit")
        arguments = json.loads(encoded)
        current = utc_naive(at or now_utc())
        queued_writer = (self.session.info.get("use_database_writer")
                         and not self.session.info.get("writer_transaction"))
        if queued_writer:
            from bot.database.session import db_writer
            if not db_writer.is_running or db_writer._stop_event.is_set():
                raise RuntimeError("Database writer is not accepting writes")
            existing_id = await self._pending_enqueue_id(data_key, operation,
                arguments, priority, current, retry_failed, respect_retry_at)
            if existing_id is not None:
                return existing_id
            pending = _enqueue_tasks.setdefault(self.session.bind, {})
            key = (data_key, operation, encoded, priority, retry_failed,
                   respect_retry_at, self.max_pending_jobs)
            task = pending.get(key)
            if task is None:
                task = asyncio.create_task(self._enqueue_mutation(
                    data_key, operation, arguments, priority, current,
                    retry_failed, respect_retry_at))
                pending[key] = task

                def release(done):
                    if pending.get(key) is done:
                        del pending[key]
                    # All screen waiters can be cancelled while the durable
                    # write completes. Retrieve failures even without a waiter.
                    if not done.cancelled():
                        done.exception()

                task.add_done_callback(release)
            return await asyncio.shield(task)
        return await self._enqueue_mutation(data_key, operation, arguments,
            priority, current, retry_failed, respect_retry_at)

    async def _pending_enqueue_id(self, data_key, operation, arguments, priority,
                                  current, retry_failed, respect_retry_at):
        row = await self.session.scalar(_PENDING_JOB_BY_KEY, {"read_job_key": data_key})
        if row is not None:
            if row.operation != operation or row.arguments != arguments:
                raise ValueError("job key reused for different operation or arguments")
            if row.priority >= priority and row.state in ("pending", "running"):
                return row.id
            if (retry_failed and respect_retry_at and row.state == "failed"
                    and row.next_attempt_at > current):
                return row.id
        return None

    async def _enqueue_mutation(self, data_key, operation, arguments, priority,
                                current, retry_failed, respect_retry_at):
        if (self.session.info.get("use_database_writer")
                and not self.session.info.get("writer_transaction")):
            from bot.database.session import db_writer
            if not db_writer.is_running or db_writer._stop_event.is_set():
                raise RuntimeError("Database writer is not accepting writes")
            # A caller may have read "missing" before the previous shared task
            # committed, then resumed after its removal from the task registry.
            existing_id = await self._pending_enqueue_id(data_key, operation,
                arguments, priority, current, retry_failed, respect_retry_at)
            if existing_id is not None:
                return existing_id
        result = []

        async def mutation(session):
            if retry_failed and respect_retry_at:
                retry = (await session.execute(select(SyncJob.id, SyncJob.state, SyncJob.next_attempt_at)
                    .where(SyncJob.data_key == data_key))).first()
                if retry is not None and retry.state == "failed" and retry.next_attempt_at > current:
                    result.append(retry.id)
                    return
            existing = await session.scalar(select(SyncJob.state).where(SyncJob.data_key == data_key))
            if existing is None or existing == "completed" or (existing == "failed" and retry_failed):
                active = await session.scalar(select(func.count()).select_from(SyncJob).where(
                    SyncJob.state.in_(("pending", "running"))))
                reserve = min(100, self.max_pending_jobs // 10)
                capacity = self.max_pending_jobs if priority >= 80 else self.max_pending_jobs - reserve
                if active >= capacity:
                    raise ValueError("refresh queue is at capacity")
            await session.execute(insert(SyncJob).values(
                data_key=data_key, operation=operation, arguments=arguments,
                state="pending", priority=priority, attempts=0, created_at=current,
                updated_at=current, next_attempt_at=current,
            ).on_conflict_do_nothing(index_elements=[SyncJob.data_key]))
            row = (await session.execute(select(SyncJob).where(
                SyncJob.data_key == data_key,
            ).execution_options(populate_existing=True))).scalar_one()
            if row.operation != operation or row.arguments != arguments:
                raise ValueError("job key reused for different operation or arguments")
            if row.state == "completed" or (row.state == "failed" and retry_failed):
                row.state = "pending"
                row.attempts = 0
                row.network_attempts = 0
                row.next_attempt_at = current
                row.lease_owner = row.lease_until = None
                row.last_error = None
            row.priority = max(priority, row.priority)
            row.updated_at = current
            result.append(row.id)

        await write_transaction(self.session, mutation)
        return result[0]

    async def claim(self, owner: str, *, at: datetime | None = None,
                    lease_seconds: int = 120,
                    operations: frozenset[str] | None = None,
                    excluded_operations: frozenset[str] = frozenset()) -> ClaimedJob | None:
        if not owner or len(owner) > 100 or lease_seconds < 1:
            raise ValueError("valid owner and positive lease required")
        current = utc_naive(at or now_utc())
        eligible = or_(
            and_(SyncJob.state == "pending", SyncJob.next_attempt_at <= current),
            and_(SyncJob.state == "running", SyncJob.lease_until <= current),
        )
        if operations is not None:
            eligible = and_(eligible, SyncJob.operation.in_(operations))
        if excluded_operations:
            eligible = and_(eligible, SyncJob.operation.not_in(excluded_operations))
        result = []

        async def mutation(session):
            candidate = select(SyncJob.id).where(eligible).order_by(
                SyncJob.priority.desc(), SyncJob.next_attempt_at, SyncJob.id,
            ).limit(1).scalar_subquery()
            row = (await session.execute(update(SyncJob).where(
                SyncJob.id == candidate, eligible,
            ).values(state="running", attempts=SyncJob.attempts + 1,
                lease_owner=owner, lease_until=current + timedelta(seconds=lease_seconds),
                updated_at=current).returning(
                    SyncJob.id, SyncJob.data_key, SyncJob.operation, SyncJob.arguments, SyncJob.attempts, SyncJob.network_attempts, SyncJob.priority, SyncJob.next_attempt_at,
                ).execution_options(synchronize_session=False))).first()
            result.append(ClaimedJob(job_id=row.id, data_key=row.data_key,
                operation=row.operation, arguments=row.arguments, attempts=row.attempts, network_attempts=row.network_attempts, priority=row.priority,
                lease_owner=owner, scheduled_at=row.next_attempt_at.replace(tzinfo=timezone.utc)) if row else None)

        await write_transaction(self.session, mutation)
        return result[0]

    async def finish(self, job: ClaimedJob, *, error_code: str | None = None,
                     at: datetime | None = None, retry_seconds: int = 60,
                     max_attempts: int = 3, consume_attempt: bool = True,
                     network_attempts: int = 0) -> bool:
        """A worker cannot finish a lease reclaimed by another worker. No raw error secrets."""
        current = utc_naive(at or now_utc())
        state = "completed" if error_code is None else (
            "failed" if consume_attempt and job.attempts >= max_attempts else "pending")
        result = []

        async def mutation(session):
            outcome = await session.execute(update(SyncJob).where(
                SyncJob.id == job.job_id, SyncJob.state == "running",
                SyncJob.lease_owner == job.lease_owner,
                SyncJob.attempts == job.attempts,
            ).values(state=state, lease_owner=None, lease_until=None,
                attempts=job.attempts if consume_attempt else max(0, job.attempts - 1),
                network_attempts=job.network_attempts + network_attempts,
                updated_at=current, next_attempt_at=current + timedelta(seconds=max(1, retry_seconds)),
                last_error=error_code[:120] if error_code else None)
              .execution_options(synchronize_session=False))
            result.append(outcome.rowcount == 1)

        await write_transaction(self.session, mutation)
        return result[0]

    async def release(self, job: ClaimedJob, *, network_attempts: int = 0) -> bool:
        """Cancellation is not a source failure; make owned work resumable immediately."""
        result = []

        async def mutation(session):
            outcome = await session.execute(update(SyncJob).where(
                SyncJob.id == job.job_id, SyncJob.state == "running",
                SyncJob.lease_owner == job.lease_owner, SyncJob.attempts == job.attempts,
            ).values(state="pending", lease_owner=None, lease_until=None,
                next_attempt_at=utc_naive(now_utc()), updated_at=utc_naive(now_utc()),
                network_attempts=job.network_attempts + network_attempts,
                attempts=func.max(0, SyncJob.attempts - 1))
                .execution_options(synchronize_session=False))
            result.append(outcome.rowcount == 1)

        await write_transaction(self.session, mutation)
        return result[0]

    async def cleanup(self, *, at: datetime | None = None, batch_size: int = 200) -> dict[str, int]:
        """Bound expendable versions; preserve latest accepted, finals and issue evidence."""
        if batch_size < 1 or batch_size > 1000:
            raise ValueError("cleanup batch_size must be between 1 and 1000")
        current = utc_naive(at or now_utc())
        policy = self.policy
        result = {}

        async def mutation(session):
            # SQL window ranks keep the newest correct snapshot even when it is old/stale.
            retained = func.json_each(DataSnapshot.payload, "$.retained_fields").table_valued("value").alias("retained")
            batch_refs = func.json_each(DataSnapshot.payload, "$.batch_validation.references").table_valued("value").alias("batch_refs")
            pinned_ids = union(select(LivePlayerGame.snapshot_id), select(PlayerGameLogRecord.snapshot_id),
                select(func.json_extract(DataSnapshot.payload, "$.final_roster_correction.previous_snapshot_id")),
                select(func.json_extract(DataSnapshot.payload, "$.final_roster_correction.confirmation_snapshot_id")),
                select(func.json_extract(batch_refs.c.value, "$.snapshot_id")).select_from(DataSnapshot)
                    .join(batch_refs, true()).where(DataSnapshot.kind == "get_player_game_batch"),
                select(func.json_extract(retained.c.value, "$.snapshot_id")).select_from(DataSnapshot).join(retained, true())).subquery()
            pinned_hashes = union(select(PlayerStatusEvidence.source_sha256), select(SourceIssue.source_sha256)).subquery()
            expendable = and_(DataSnapshot.kind.not_in(("player_status_review", "identity_review", "source_evidence")),
                func.json_extract(DataSnapshot.payload, "$.final_roster_correction").is_(None),
                DataSnapshot.id.not_in(select(pinned_ids.c.snapshot_id).where(pinned_ids.c.snapshot_id.is_not(None))),
                DataSnapshot.content_sha256.not_in(select(pinned_hashes.c.source_sha256).where(pinned_hashes.c.source_sha256.is_not(None))))
            ranked = select(DataSnapshot.id, DataSnapshot.fetched_at, DataSnapshot.kind,
                DataSnapshot.game_status, func.row_number().over(
                    partition_by=(DataSnapshot.data_key, DataSnapshot.game_status),
                    order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()),
                ).label("version_rank"), func.row_number().over(
                    partition_by=DataSnapshot.data_key,
                    order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()),
                ).label("key_rank")).where(DataSnapshot.accepted.is_(True)).subquery()
            live = and_(ranked.c.game_status.in_(("live", "scheduled")), or_(
                ranked.c.version_rank > policy.live_versions_per_key,
                ranked.c.fetched_at < current - timedelta(hours=policy.live_hours)))
            final = and_(ranked.c.game_status == "final",
                ranked.c.version_rank > policy.final_versions_per_key)
            ordinary = and_(ranked.c.game_status.is_(None),
                ranked.c.version_rank > policy.ordinary_versions_per_key)
            good = select(DataSnapshot.id, func.row_number().over(
                partition_by=DataSnapshot.data_key,
                order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()),
            ).label("rank")).where(DataSnapshot.accepted.is_(True), unblocked()).subquery()
            candidates = (
                select(DataSnapshot.id)
                .join(ranked, ranked.c.id == DataSnapshot.id)
                .where(
                    ranked.c.key_rank > 1,
                    or_(live, final, ordinary),
                    DataSnapshot.id.not_in(select(good.c.id).where(good.c.rank == 1)),
                    expendable,
                )
                .limit(batch_size)
            )
            removed = await session.execute(
                delete(DataSnapshot)
                .where(DataSnapshot.id.in_(candidates))
                .execution_options(synchronize_session=False)
            )
            result["versions"] = removed.rowcount
            diagnostics = select(DataSnapshot.id, DataSnapshot.fetched_at,
                func.row_number().over(order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()))
                .label("rank")).where(DataSnapshot.accepted.is_(False)).subquery()
            diagnostic_candidates = (
                select(DataSnapshot.id)
                .join(diagnostics, diagnostics.c.id == DataSnapshot.id)
                .where(
                    or_(
                        diagnostics.c.rank > policy.diagnostic_limit,
                        diagnostics.c.fetched_at
                        < current - timedelta(days=policy.diagnostic_days),
                    ),
                    expendable,
                )
                .limit(batch_size)
            )
            removed = await session.execute(
                delete(DataSnapshot)
                .where(DataSnapshot.id.in_(diagnostic_candidates))
                .execution_options(synchronize_session=False)
            )
            result["diagnostics"] = removed.rowcount
            expired_jobs = (
                select(SyncJob.id)
                .where(
                    or_(
                        and_(
                            SyncJob.state == "completed",
                            SyncJob.updated_at
                            < current - timedelta(days=policy.completed_job_days),
                        ),
                        and_(
                            SyncJob.state == "failed",
                            SyncJob.updated_at
                            < current - timedelta(days=policy.failed_job_days),
                        ),
                    )
                )
                .limit(batch_size)
            )
            removed = await session.execute(
                delete(SyncJob)
                .where(SyncJob.id.in_(expired_jobs))
                .execution_options(synchronize_session=False)
            )
            result["jobs"] = removed.rowcount

        await write_transaction(self.session, mutation)
        return result
