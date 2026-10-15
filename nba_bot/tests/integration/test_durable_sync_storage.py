"""Observable persistence, exclusions, leasing and bounded retention on isolated SQLite."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import DataSnapshot, SourceIssue, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.database.writer import AsyncDatabaseWriter
from bot.schemas.sync import RetentionPolicy, SnapshotInput

NOW = datetime(2026, 10, 6, 10, tzinfo=timezone.utc)


def observation(**changes):
    values = dict(data_key="boxscore:0025000046", kind="boxscore",
        payload={"game_id": "0025000046", "points": 47}, source="test-reference",
        source_family="independent-test", source_version="1", fetched_at=NOW,
        fresh_until=NOW + timedelta(seconds=60), coverage_status="complete",
        verification_status="source_matched", known_fields={"points"}, game_status="live")
    values.update(changes)
    return SnapshotInput(**values)


@pytest_asyncio.fixture
async def storage(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + (tmp_path / "sync.sqlite").as_posix())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(Base.metadata.create_all)  # additive schema is idempotent
    maker = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(maker)
    import bot.database.session as production
    monkeypatch.setattr(production, "engine", engine)
    monkeypatch.setattr(production, "db_writer", writer)
    writer.start()
    try:
        yield maker
    finally:
        await writer.stop()
        await engine.dispose()


@pytest.mark.asyncio
async def test_snapshot_survives_session_and_preserves_leading_zero_id(storage):
    async with storage() as session:
        snapshot_id, accepted, _ = await SyncRepository(session).publish(observation())
        assert accepted
    async with storage() as session:
        row = await SyncRepository(session).latest("boxscore:0025000046")
        assert row.snapshot_id == snapshot_id
        assert row.payload["game_id"] == "0025000046"
        assert row.fetched_at == NOW
        assert row.fresh_until == NOW + timedelta(seconds=60)


@pytest.mark.asyncio
async def test_snapshot_reads_keep_parameters_separate_and_observe_quarantine(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        key_a, key_b = "boxscore:0000000001", "boxscore:0000000002"
        first, accepted, _ = await repo.publish(observation(data_key=key_a))
        assert accepted
        other, accepted, _ = await repo.publish(observation(data_key=key_b))
        assert accepted
        assert (await repo.latest(key_a)).snapshot_id == first
        assert (await repo.latest(key_b)).snapshot_id == other
        newer, accepted, _ = await repo.publish(observation(
            data_key=key_a, fetched_at=NOW + timedelta(seconds=1),
            payload={"game_id": "0025000046", "points": 48}))
        assert accepted
        assert (await repo.latest(key_a)).snapshot_id == newer
        assert (await repo.latest(key_a, first)).snapshot_id == first
        assert await repo.latest(key_b, first) is None
        await repo.quarantine(issue_key="one-key", source="test-reference",
                              source_sha256="b" * 64, data_key=key_a, evidence={"scope": key_a})
        assert await repo.latest(key_a) is None
        assert await repo.latest(key_a, first) is None
        assert (await repo.latest(key_b)).snapshot_id == other


@pytest.mark.asyncio
async def test_scoreboard_game_lookup_keeps_ids_and_exclusion_scope(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        def board(key, game, **changes):
            return observation(data_key=key, kind="get_scoreboard", game_status="scheduled",
                known_fields=frozenset(), payload={"value": {"date_str": "2026-10-06",
                    "games": [{"game_id": game}]}}, **changes)
        first, accepted, _ = await repo.publish(board("board:a", "0000000001"))
        assert accepted
        second, accepted, _ = await repo.publish(board("board:b", "0000000002"))
        assert accepted
        assert (await repo.scoreboard_for_game("0000000001")).snapshot_id == first
        assert (await repo.scoreboard_for_game("0000000002")).snapshot_id == second
        assert await repo.scoreboard_for_game("1") is None
        await repo.publish(board("board:c", "0000000001", verification_status="disputed",
                                 fetched_at=NOW + timedelta(seconds=2)))
        assert (await repo.scoreboard_for_game("0000000001")).snapshot_id == first
        await repo.quarantine(issue_key="one-board", source="test-reference",
                              source_sha256="c" * 64, data_key="board:a", evidence={"board": "a"})
        assert await repo.scoreboard_for_game("0000000001") is None
        assert (await repo.scoreboard_for_game("0000000002")).snapshot_id == second


@pytest.mark.asyncio
async def test_job_lookup_does_not_reuse_previous_key_or_id(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        first = await repo.enqueue("bio:1", "bio", {"player_id": 1}, priority=10, at=NOW)
        second = await repo.enqueue("bio:2", "bio", {"player_id": 2}, priority=20, at=NOW)
    async with storage() as session:
        repo = SyncRepository(session)
        for key, job_id, player in (("bio:1", first, 1), ("bio:2", second, 2), ("bio:1", first, 1)):
            assert (await repo.get_job_by_key(key)).arguments == {"player_id": player}
            assert (await repo.get_job_by_id(job_id)).data_key == key
        assert await repo.get_job_by_key("bio:missing") is None
        assert await repo.get_job_by_id(second + 100) is None
        assert (await repo.claim("worker", at=NOW)).job_id == second
    async with storage() as session:
        repo = SyncRepository(session)
        assert (await repo.get_job_by_id(second)).state == "running"
        assert (await repo.get_job_by_key("bio:1")).state == "pending"


@pytest.mark.asyncio
@pytest.mark.parametrize("changes,reason", [
    ({"fetched_at": NOW - timedelta(seconds=1)}, "older_observation"),
    ({"coverage_status": "partial"}, "less_complete_response"),
    ({"known_fields": frozenset()}, "lost_known_fields"),
    ({"game_status": "scheduled"}, "game_status_regression"),
    ({"verification_status": "disputed"}, "source_disputed"),
])
async def test_rejected_response_preserves_last_correct_snapshot(storage, changes, reason):
    async with storage() as session:
        repo = SyncRepository(session)
        original, _, _ = await repo.publish(observation())
        values = dict(fetched_at=NOW + timedelta(seconds=10))
        values.update(changes)
        _, accepted, actual = await repo.publish(observation(**values))
        assert not accepted and actual == reason
        assert (await repo.latest("boxscore:0025000046")).snapshot_id == original


@pytest.mark.asyncio
async def test_quarantine_excludes_existing_snapshot_and_keeps_independent_source(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        old_id, _, _ = await repo.publish(observation())
        await repo.publish(observation(source="disputed-file", fetched_at=NOW + timedelta(seconds=1)))
        args = dict(issue_key="file:1", source="disputed-file", source_sha256="a" * 64,
                    evidence={"row": 1, "reason": "identity conflict"})
        await repo.quarantine(**args)
        await repo.quarantine(**args)
        assert (await repo.latest("boxscore:0025000046")).snapshot_id == old_id
        with pytest.raises(ValueError, match="conflicting"):
            await repo.quarantine(**{**args, "evidence": {"row": 2}})
        assert await session.scalar(select(func.count()).select_from(SourceIssue)) == 1


@pytest.mark.asyncio
async def test_dedup_priority_and_claim_are_single_writer_atomic(storage):
    async def enqueue():
        async with storage() as session:
            return await SyncRepository(session).enqueue("boxscore:0012600025", "boxscore",
                {"game_id": "0012600025"}, at=NOW)
    ids = await asyncio.gather(*(enqueue() for _ in range(5)))
    assert len(set(ids)) == 1
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("history", "history", {}, priority=1, at=NOW)
        await repo.enqueue("boxscore:0012600025", "boxscore", {"game_id": "0012600025"},
                          priority=100, at=NOW)
        job = await repo.claim("first", at=NOW)
        assert job.data_key == "boxscore:0012600025" and job.attempts == 1
        assert (await repo.claim("second", at=NOW)).data_key == "history"
        assert await repo.claim("third", at=NOW) is None


@pytest.mark.asyncio
async def test_expired_lease_recovered_and_old_worker_cannot_finish(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("key", "bio", {"player_id": 1}, at=NOW)
        old = await repo.claim("old", at=NOW, lease_seconds=5)
    async with storage() as session:
        repo = SyncRepository(session)
        new = await repo.claim("new", at=NOW + timedelta(seconds=6))
        assert new.job_id == old.job_id and new.attempts == 2
        assert not await repo.finish(old, at=NOW + timedelta(seconds=7))
        assert await repo.finish(new, at=NOW + timedelta(seconds=7))


@pytest.mark.asyncio
async def test_retry_backoff_and_failed_job_not_restarted_by_repeated_click(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("key", "bio", {}, at=NOW)
        job = await repo.claim("worker", at=NOW)
        await repo.finish(job, error_code="TimeoutError", at=NOW, retry_seconds=20, max_attempts=2)
        await repo.enqueue("key", "bio", {}, priority=100, at=NOW)
        assert await repo.claim("worker", at=NOW + timedelta(seconds=19)) is None
        job = await repo.claim("worker", at=NOW + timedelta(seconds=20))
        await repo.finish(job, error_code="TimeoutError", at=NOW, max_attempts=2)
        await repo.enqueue("key", "bio", {}, at=NOW)
        assert await repo.claim("worker", at=NOW + timedelta(days=1)) is None
        await repo.enqueue("key", "bio", {}, at=NOW, retry_failed=True)
        assert (await repo.claim("worker", at=NOW)).attempts == 1


@pytest.mark.asyncio
async def test_conflicting_key_is_not_silently_repurposed(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("key", "bio", {"player_id": 1}, at=NOW)
        with pytest.raises(ValueError, match="different operation"):
            await repo.enqueue("key", "bio", {"player_id": 2}, at=NOW)
        assert (await repo.claim("worker", at=NOW)).arguments == {"player_id": 1}


@pytest.mark.asyncio
async def test_retention_keeps_latest_stale_and_finals_but_bounds_diagnostics(storage):
    policy = RetentionPolicy(live_versions_per_key=2, diagnostic_limit=2)
    async with storage() as session:
        repo = SyncRepository(session, policy)
        for n in range(6):
            await repo.publish(observation(fetched_at=NOW + timedelta(seconds=n), fresh_until=None))
        final, _, _ = await repo.publish(observation(
            fetched_at=NOW + timedelta(seconds=10), game_status="final", fresh_until=None))
        for n in range(6):
            await repo.publish(observation(fetched_at=NOW + timedelta(seconds=20+n),
                                          verification_status="disputed", fresh_until=None))
        await repo.cleanup(at=NOW + timedelta(hours=8))
        assert (await repo.latest("boxscore:0025000046")).snapshot_id == final
        assert await session.scalar(select(func.count()).select_from(DataSnapshot).where(
            DataSnapshot.accepted.is_(True))) == 1
        assert await session.scalar(select(func.count()).select_from(DataSnapshot).where(
            DataSnapshot.accepted.is_(False))) == 2
        await repo.cleanup(at=NOW + timedelta(days=8))
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 1


@pytest.mark.asyncio
async def test_cleanup_keeps_active_work_and_permanent_exclusion_evidence(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("done", "bio", {}, at=NOW)
        await repo.finish(await repo.claim("worker", at=NOW), at=NOW)
        await repo.enqueue("pending", "bio", {}, at=NOW)
        await repo.quarantine(issue_key="proof", source="bad-source", source_sha256="a"*64,
                              evidence={"proof": "preserve"})
        await repo.cleanup(at=NOW + timedelta(days=40))
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == 1
        assert await session.scalar(select(func.count()).select_from(SourceIssue)) == 1


def test_naive_time_rejected_and_contract_frozen():
    with pytest.raises(ValidationError, match="timezone-aware"):
        observation(fetched_at=NOW.replace(tzinfo=None))
    with pytest.raises(ValidationError, match="frozen"):
        observation().coverage_status = "partial"


@pytest.mark.asyncio
async def test_queue_capacity_preserves_dedup_and_refuses_new_work(storage):
    async with storage() as session:
        repo = SyncRepository(session, max_pending_jobs=1)
        original = await repo.enqueue("key", "bio", {}, at=NOW)
        assert await repo.enqueue("key", "bio", {}, at=NOW) == original
        with pytest.raises(ValueError, match="capacity"):
            await repo.enqueue("other", "bio", {}, at=NOW)


@pytest.mark.asyncio
async def test_attempt_fences_reclaimed_lease_even_with_same_worker_id(storage):
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue("key", "bio", {}, at=NOW)
        old = await repo.claim("same-worker", at=NOW, lease_seconds=1)
        new = await repo.claim("same-worker", at=NOW + timedelta(seconds=2))
        assert not await repo.finish(old, at=NOW + timedelta(seconds=2))
        assert await repo.finish(new, at=NOW + timedelta(seconds=2))
