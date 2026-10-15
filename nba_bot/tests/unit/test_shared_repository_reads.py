import asyncio
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from bot.database.base import Base
from bot.database.models import SeasonArchive, SourceIssue, TeamSeasonAppearance
from bot.database.read_session import ShortReadSession
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.database.shared_repository_reads import _groups


@pytest_asyncio.fixture
async def database(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///"+(tmp_path / "shared.sqlite").as_posix())
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.execute(SeasonArchive.__table__.insert().values(
            season_id="2015-16", decade="2010s", champion_name="A", runner_up_name="B", finals_score="4-2"))
        await connection.execute(TeamSeasonAppearance.__table__.insert().values(
            season="2015-16", season_type="Regular Season", team_id=1, team_name="A", team_tri="AAA",
            player_id=2544, player_name="Sample", games_played=5, source="fixture", source_version="1",
            fetched_at=datetime(2026, 10, 15), coverage_status="partial"))

    async def source_ids(self):
        return {}

    monkeypatch.setattr(SeasonRosterRepository, "_source_ids", source_ids)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_archive_reads_across_instances_are_owned_and_mutably_isolated(database, monkeypatch):
    started, finish = asyncio.Event(), asyncio.Event()
    original = ArchiveRepository._with_official_final
    calls = []

    async def blocked(self, row):
        calls.append(self.session)
        started.set()
        await finish.wait()
        return await original(self, row)

    monkeypatch.setattr(ArchiveRepository, "_with_official_final", blocked)
    sessions = [ShortReadSession(bind=database) for _ in range(10)]
    tasks = [asyncio.create_task(ArchiveRepository(s).get_season("2015-16")) for s in sessions]
    try:
        await started.wait()
        await asyncio.sleep(0)
        tasks[0].cancel()
        with pytest.raises(asyncio.CancelledError):
            await tasks[0]
        await sessions[0].close()
        assert len(calls) == 1 and calls[0] not in sessions
        finish.set()
        results = await asyncio.gather(*tasks[1:])
        results[0].champion_name = "Changed"
        assert all(row.champion_name == "A" for row in results[1:])
        assert database.pool.checkedout() == 0 and not _groups[database].pending
        async with database.begin() as connection:
            await connection.execute(update(SeasonArchive).values(champion_name="New"))
        assert (await ArchiveRepository(sessions[1]).get_season("2015-16")).champion_name == "New"
    finally:
        finish.set()
        await asyncio.gather(*tasks, return_exceptions=True)
        for s in sessions:
            await s.close()


@pytest.mark.asyncio
async def test_competition_keys_and_new_quarantine_are_observed(database, monkeypatch):
    original = SeasonRosterRepository._appearances
    started, finish = asyncio.Event(), asyncio.Event()
    calls = []

    async def blocked(self, records):
        calls.append(self.session)
        started.set()
        await finish.wait()
        return await original(self, records)

    monkeypatch.setattr(SeasonRosterRepository, "_appearances", blocked)
    async with ShortReadSession(bind=database) as reader:
        first = asyncio.create_task(SeasonRosterRepository(reader).get_player_season_appearances(2544))
        second = asyncio.create_task(SeasonRosterRepository(reader).get_player_season_appearances(2544))
        other = asyncio.create_task(SeasonRosterRepository(reader).get_player_season_appearances(2544, "Playoffs"))
        await started.wait()
        await asyncio.sleep(.03)
        finish.set()
        a, b, playoffs = await asyncio.gather(first, second, other)
        assert len(calls) == 2 and len(a) == len(b) == 1 and playoffs == []
        a[0].model_fields_set.clear()
        assert b[0].model_fields_set
        async with database.begin() as connection:
            await connection.execute(SourceIssue.__table__.insert().values(
                issue_key="quarantine", source="fixture", source_sha256="a"*64,
                evidence={"kind": "participation", "player_id": 2544, "season": "2015-16", "source_version": "1"},
                recorded_at=datetime(2026, 10, 15)))
        assert await SeasonRosterRepository(reader).get_player_season_appearances(2544) == []
    assert database.pool.checkedout() == 0


@pytest.mark.asyncio
async def test_transactional_session_keeps_uncommitted_identity_and_subclass_state(database):
    async with AsyncSession(bind=database, expire_on_commit=False) as transaction:
        row = await transaction.get(SeasonArchive, "2015-16")
        row.champion_name = "Uncommitted"
        await transaction.flush()
        assert await ArchiveRepository(transaction).get_season("2015-16") is row
        assert row.champion_name == "Uncommitted"
        await transaction.rollback()
    assert database not in _groups

    class Specialized(ArchiveRepository):
        def __init__(self, reader, *, required):
            super().__init__(reader)
            self.required = required

    async with ShortReadSession(bind=database) as reader:
        assert (await Specialized(reader, required=True).get_season("2015-16")).champion_name == "A"
    assert database not in _groups


@pytest.mark.asyncio
async def test_memory_and_connection_bound_readers_do_not_share():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.execute(SeasonArchive.__table__.insert().values(
                season_id="2015-16", decade="2010s", champion_name="A", runner_up_name="B", finals_score="4-2"))
            async with ShortReadSession(bind=connection) as reader:
                assert (await ArchiveRepository(reader).get_season("2015-16")).champion_name == "A"
        async with ShortReadSession(bind=engine) as reader:
            assert (await ArchiveRepository(reader).get_season("2015-16")).champion_name == "A"
        assert engine not in _groups
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_different_engines_do_not_merge(database, tmp_path):
    other = create_async_engine("sqlite+aiosqlite:///"+(tmp_path / "other.sqlite").as_posix())
    try:
        async with other.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
            await connection.execute(SeasonArchive.__table__.insert().values(
                season_id="2015-16", decade="2010s", champion_name="Other", runner_up_name="B", finals_score="4-2"))
        async with ShortReadSession(bind=database) as a, ShortReadSession(bind=other) as b:
            values = await asyncio.gather(ArchiveRepository(a).get_season("2015-16"),
                                          ArchiveRepository(b).get_season("2015-16"))
            assert [row.champion_name for row in values] == ["A", "Other"]
    finally:
        await other.dispose()


@pytest.mark.asyncio
async def test_last_cancelled_waiter_releases_supplier_and_new_read_can_start(database, monkeypatch):
    started, finish = asyncio.Event(), asyncio.Event()
    original = ArchiveRepository._with_official_final

    async def blocked(self, row):
        started.set()
        await finish.wait()
        return await original(self, row)

    monkeypatch.setattr(ArchiveRepository, "_with_official_final", blocked)
    async with ShortReadSession(bind=database) as reader:
        task = asyncio.create_task(ArchiveRepository(reader).get_season("2015-16"))
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        finish.set()
        await asyncio.sleep(.03)
        assert not _groups[database].pending and database.pool.checkedout() == 0
        assert (await ArchiveRepository(reader).get_season("2015-16")).champion_name == "A"


@pytest.mark.asyncio
@pytest.mark.parametrize("method,args", [
    ("get_player_teams", (2544, "2015-16")),
    ("get_appearances", (1, "2015-16")),
])
async def test_other_appearance_methods_share_and_keep_team_period_keys(database, monkeypatch, method, args):
    original = SeasonRosterRepository._appearances
    started, finish = asyncio.Event(), asyncio.Event()
    calls = []

    async def blocked(self, records):
        calls.append(self.session)
        started.set()
        await finish.wait()
        return await original(self, records)

    monkeypatch.setattr(SeasonRosterRepository, "_appearances", blocked)
    async with ShortReadSession(bind=database) as reader:
        tasks = [asyncio.create_task(getattr(SeasonRosterRepository(reader), method)(*args)) for _ in range(5)]
        await started.wait()
        await asyncio.sleep(0)
        finish.set()
        results = await asyncio.gather(*tasks)
        assert len(calls) == 1 and all(len(rows) == 1 and rows[0].team_tri == "AAA" for rows in results)
        results[0].clear()
        assert len(results[1]) == 1
        assert await getattr(SeasonRosterRepository(reader), method)(args[0], "2016-17") == []
        assert len(calls) == 2
    assert database.pool.checkedout() == 0


@pytest.mark.asyncio
async def test_shared_exception_releases_owned_facade_and_is_not_cached(database, monkeypatch):
    original = ArchiveRepository._with_official_final
    started, finish = asyncio.Event(), asyncio.Event()
    calls = []

    async def failed(self, row):
        calls.append(self.session)
        started.set()
        await finish.wait()
        raise ValueError("supplier failed")

    monkeypatch.setattr(ArchiveRepository, "_with_official_final", failed)
    async with ShortReadSession(bind=database) as reader:
        tasks = [asyncio.create_task(ArchiveRepository(reader).get_season("2015-16")) for _ in range(5)]
        await started.wait()
        await asyncio.sleep(0)
        finish.set()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert len(calls) == 1 and all(isinstance(error, ValueError) for error in results)
        assert database.pool.checkedout() == 0 and not _groups[database].pending
        monkeypatch.setattr(ArchiveRepository, "_with_official_final", original)
        assert (await ArchiveRepository(reader).get_season("2015-16")).champion_name == "A"
