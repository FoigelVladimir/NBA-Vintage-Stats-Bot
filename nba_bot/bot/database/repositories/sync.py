"""Persistent observations and a leased refresh queue, using the single writer."""
from datetime import datetime, timedelta, timezone
import hashlib
import json

from sqlalchemy import and_, delete, exists, func, or_, select, true, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import DataSnapshot, SourceIssue, SyncJob
from bot.database.write_operations import write_transaction
from bot.schemas.sync import ClaimedJob, RetentionPolicy, SnapshotInput, StoredSnapshot


def utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timezone-aware time required")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def publication_fields(kind, payload, fields):
    """Compare source facts, excluding presentation and scheduled zero placeholders."""
    import re
    if kind == "get_scoreboard":
        optional = (".arena", ".start_time_msk", ".display_date_msk", ".series_note")
        scheduled = {g["game_id"] for g in payload.get("value", {}).get("games", [])
                     if g.get("status") == "scheduled" and
                     not any(g.get("home_periods", []) + g.get("away_periods", []))}
        return frozenset(f for f in fields if not f.endswith(optional) and not any(
            re.match(r"value\.games\[" + gid + r"\]\.(home|away)_periods\[", f)
            for gid in scheduled))
    if kind == "get_team_stats":
        value = payload.get("value", {})
        if isinstance(value, dict) and value.get("is_preseason_empty") is True:
            metrics = {"pace", "ortg", "drtg", "net_rating", "pace_rank", "ortg_rank",
                       "drtg_rank", "pts_per_game", "opp_pts_per_game"}
            # Legacy zero placeholders from a season without games are not observations.
            placeholders = {"value." + key for key in metrics if value.get(key) in (None, 0)}
            return frozenset(fields - placeholders)
    if kind == "get_game_box_score":
        # NBA.com may remove a listed non-participant during a game. Such a
        # row has no observed playing statistics to lose; played rows remain guarded.
        value = payload.get("value", {})
        nonparticipants = set()
        for side in ("home_team", "away_team"):
            for player in value.get(side, {}).get("all_players", []):
                if (player.get("is_dnp") is True and player.get("minutes") == "DNP"
                        and all(player.get(k) in (None, 0) for k in
                            ("pts", "reb", "ast", "stl", "blk", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "plus_minus", "fg_pct"))):
                    nonparticipants.add(f"value.{side}.all_players[{player['player_id']}].")
        return frozenset(f for f in fields if ".starters[" not in f and ".bench[" not in f
            and not any(f.startswith(prefix) for prefix in nonparticipants))
    return fields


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


def retain_scoreboard_start_times(observation, previous):
    """Retain an attested schedule field without hiding lost sporting facts."""
    if previous is None or observation.kind != 'get_scoreboard':
        return observation
    import copy
    payload = copy.deepcopy(observation.payload)
    current = payload.get('value', {})
    old = previous.payload.get('value', {})
    if current.get('date_str') != old.get('date_str'):
        return observation
    old_games = {g['game_id']: g for g in old.get('games', [])}
    retained = dict(payload.get('retained_fields', {}))
    for game in current.get('games', []):
        prior = old_games.get(game['game_id'])
        if prior is None or any(game.get(k) != prior.get(k) for k in ('home_team_id', 'away_team_id')):
            continue
        for field in ('start_time_utc','start_time_msk','display_date_msk'):
            if field!='start_time_utc' and game.get('start_time_utc')!=prior.get('start_time_utc'):
                continue
            if game.get(field) is None and prior.get(field) is not None:
                game[field] = prior[field]
                key = f"value.games[{game['game_id']}].{field}"
                retained[key] = previous.payload.get('retained_fields', {}).get(key, {
                    'snapshot_id': previous.snapshot_id,
                    'source_sha256': previous.content_sha256,
                    'fetched_at': previous.fetched_at.isoformat(),
                })
    if retained:
        from bot.services.sync_sources import observed_fields
        payload['retained_fields'] = retained
        return observation.model_copy(update={'payload': payload, 'known_fields': observed_fields(current)})
    return observation


def unblocked():
    return ~exists(select(SourceIssue.id).where(
        SourceIssue.blocks_publication.is_(True),
        SourceIssue.source == DataSnapshot.source,
        or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == DataSnapshot.data_key),
    ))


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
        games = func.json_each(DataSnapshot.payload, "$.value.games").table_valued("value").alias("game")
        row = await self.session.scalar(select(DataSnapshot).join(games, true()).where(
            DataSnapshot.kind == "get_scoreboard", DataSnapshot.accepted.is_(True), unblocked(),
            func.json_extract(games.c.value, "$.game_id") == game_id,
        ).order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(1))
        return snapshot_dto(row) if row is not None else None

    async def latest(self, data_key: str, snapshot_id: int | None = None) -> StoredSnapshot | None:
        query = select(DataSnapshot).where(
            DataSnapshot.data_key == data_key, DataSnapshot.accepted.is_(True), unblocked(),
        )
        if snapshot_id is not None:
            query = query.where(DataSnapshot.id == snapshot_id)
        row = (await self.session.execute(query.order_by(
            DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc(),
        ).limit(1))).scalar_one_or_none()
        return snapshot_dto(row) if row else None

    async def publish(self, observation: SnapshotInput, *,
                      job: ClaimedJob | None = None) -> tuple[int, bool, str | None]:
        """Keep immutable evidence; an older/less complete/disputed result cannot publish."""
        body = json.dumps(observation.payload, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False)
        if len(body.encode("utf-8")) > self.policy.max_payload_bytes:
            raise ValueError("snapshot payload exceeds bounded storage policy")
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        original_observation = observation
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
            blocked = (await session.execute(select(SourceIssue.id).where(
                SourceIssue.blocks_publication.is_(True),
                SourceIssue.source == observation.source,
                or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == observation.data_key),
            ).limit(1))).scalar_one_or_none()
            previous = await SyncRepository(session, self.policy).latest(observation.data_key)
            observation = retain_scoreboard_start_times(observation, previous)
            effective_body = json.dumps(observation.payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
            if len(effective_body.encode('utf-8')) > self.policy.max_payload_bytes:
                raise ValueError('merged snapshot exceeds bounded storage policy')
            effective_digest = hashlib.sha256(effective_body.encode('utf-8')).hexdigest()
            reason = None
            if blocked is not None or observation.verification_status == "disputed":
                reason = "source_disputed"
            elif previous is not None:
                rank = {"unknown": 0, "partial": 1, "complete": 2}
                phase = {None: 0, "scheduled": 1, "live": 2, "final": 3}
                if observation.kind == 'get_scoreboard' and observation.payload['value']['date_str'] != previous.payload['value']['date_str']:
                    reason = 'scoreboard_date_mismatch'
                elif observation.fetched_at <= previous.fetched_at:
                    reason = "older_observation"
                elif phase[observation.game_status] < phase[previous.game_status]:
                    reason = "game_status_regression"
                elif rank[observation.coverage_status] < rank[previous.coverage_status]:
                    reason = "less_complete_response"
                elif not publication_fields(observation.kind, observation.payload, observation.known_fields).issuperset(
                        publication_fields(previous.kind, previous.payload, previous.known_fields)):
                    reason = "lost_known_fields"
                if reason is None and observation.kind == "get_scoreboard":
                    old_games = {g["game_id"]: g for g in previous.payload["value"]["games"]}
                    for game in observation.payload["value"]["games"]:
                        old = old_games.get(game["game_id"])
                        if old and (phase[game["status"]] < phase[old["status"]] or
                                    (game["home_team_id"], game["away_team_id"]) !=
                                    (old["home_team_id"], old["away_team_id"])):
                            reason = "game_status_or_identity_regression"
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
                from bot.database.repositories.player_game_logs import PlayerGameLogRepository
                await PlayerGameLogRepository(session).publish(observation, row.id)
                from bot.database.team_metadata import apply_team_metadata
                await apply_team_metadata(session, observation)
                from bot.services.player_status_sync import apply_roster_status
                await apply_roster_status(session, observation, row.id, effective_digest)
                from bot.services.player_stats_sync import PlayerStatsIncrementalUpdater
                await PlayerStatsIncrementalUpdater.batch_upsert_game_performance(session, observation, row.id)
                await PlayerStatsIncrementalUpdater.publish_official_batch(session, observation)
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
                if active >= self.max_pending_jobs:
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
                    SyncJob.id, SyncJob.data_key, SyncJob.operation, SyncJob.arguments, SyncJob.attempts, SyncJob.priority,
                ).execution_options(synchronize_session=False))).first()
            result.append(ClaimedJob(job_id=row.id, data_key=row.data_key,
                operation=row.operation, arguments=row.arguments, attempts=row.attempts, priority=row.priority,
                lease_owner=owner) if row else None)

        await write_transaction(self.session, mutation)
        return result[0]

    async def finish(self, job: ClaimedJob, *, error_code: str | None = None,
                     at: datetime | None = None, retry_seconds: int = 60,
                     max_attempts: int = 3, consume_attempt: bool = True) -> bool:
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
                updated_at=current, next_attempt_at=current + timedelta(seconds=max(1, retry_seconds)),
                last_error=error_code[:120] if error_code else None)
              .execution_options(synchronize_session=False))
            result.append(outcome.rowcount == 1)

        await write_transaction(self.session, mutation)
        return result[0]

    async def release(self, job: ClaimedJob) -> bool:
        """Cancellation is not a source failure; make owned work resumable immediately."""
        result = []

        async def mutation(session):
            outcome = await session.execute(update(SyncJob).where(
                SyncJob.id == job.job_id, SyncJob.state == "running",
                SyncJob.lease_owner == job.lease_owner, SyncJob.attempts == job.attempts,
            ).values(state="pending", lease_owner=None, lease_until=None,
                next_attempt_at=utc_naive(now_utc()), updated_at=utc_naive(now_utc()),
                attempts=func.max(0, SyncJob.attempts - 1))
                .execution_options(synchronize_session=False))
            result.append(outcome.rowcount == 1)

        await write_transaction(self.session, mutation)
        return result[0]

    async def cleanup(self, *, at: datetime | None = None) -> dict[str, int]:
        """Bound expendable versions; preserve latest accepted, finals and issue evidence."""
        current = utc_naive(at or now_utc())
        policy = self.policy
        result = {}

        async def mutation(session):
            # SQL window ranks keep the newest correct snapshot even when it is old/stale.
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
            removed = await session.execute(delete(DataSnapshot).where(DataSnapshot.id.in_(
                select(ranked.c.id).where(ranked.c.key_rank > 1, or_(live, final, ordinary)),
            ), DataSnapshot.id.not_in(select(good.c.id).where(good.c.rank == 1)))
              .execution_options(synchronize_session=False))
            result["versions"] = removed.rowcount
            diagnostics = select(DataSnapshot.id, DataSnapshot.fetched_at,
                func.row_number().over(order_by=(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()))
                .label("rank")).where(DataSnapshot.accepted.is_(False)).subquery()
            removed = await session.execute(delete(DataSnapshot).where(DataSnapshot.id.in_(
                select(diagnostics.c.id).where(or_(diagnostics.c.rank > policy.diagnostic_limit,
                    diagnostics.c.fetched_at < current - timedelta(days=policy.diagnostic_days))),
            )).execution_options(synchronize_session=False))
            result["diagnostics"] = removed.rowcount
            removed = await session.execute(delete(SyncJob).where(or_(
                and_(SyncJob.state == "completed",
                     SyncJob.updated_at < current - timedelta(days=policy.completed_job_days)),
                and_(SyncJob.state == "failed",
                     SyncJob.updated_at < current - timedelta(days=policy.failed_job_days)),
            )).execution_options(synchronize_session=False))
            result["jobs"] = removed.rowcount

        await write_transaction(self.session, mutation)
        return result
