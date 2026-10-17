import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier, Lock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine

from bot.database.archive_reader_pool import open_archive_reader, _pools


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "facts.sqlite"
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE facts(value INTEGER)")
        connection.execute("INSERT INTO facts VALUES (10)")
        connection.commit()
    owner = create_engine("sqlite:///" + path.as_posix())
    try:
        yield owner, path
    finally:
        owner.dispose()


def test_reuses_readonly_connection_and_sees_new_commits(database):
    owner, path = database
    first = open_archive_reader(owner, path)
    driver = first.driver_connection
    assert first.execute("SELECT value FROM facts").fetchone()[0] == 10
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        first.execute("UPDATE facts SET value=99")
    first.close()
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("UPDATE facts SET value=20")
        writer.commit()
    second = open_archive_reader(owner, path)
    try:
        assert second.driver_connection is driver
        assert second.execute("SELECT value FROM facts").fetchone()[0] == 20
    finally:
        second.close()


@pytest.mark.asyncio
async def test_default_archive_and_unscoped_history_reads_reuse_the_configured_pool(database, monkeypatch):
    from bot.database import archive_read_repository, primary_history, session

    _, path = database
    owner = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    monkeypatch.setattr(session, "engine", owner)
    try:
        first = archive_read_repository._connect()
        driver = first.driver_connection
        first.close()
        second = archive_read_repository._connect()
        assert second.driver_connection is driver
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            second.execute("UPDATE facts SET value=99")
        second.close()
        assert primary_history.rows("SELECT value FROM facts") == [{"value": 10}]
        pool = _pools[owner.sync_engine][0].pool
        assert pool.checkedout() == 0 and pool.checkedin() == 1
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE facts SET value=20")
            writer.commit()
        assert primary_history.rows("SELECT value FROM facts") == [{"value": 20}]
        with pytest.raises(sqlite3.OperationalError, match="no such function"):
            primary_history.rows("SELECT nonexistent_function(value) FROM facts")
        assert pool.checkedout() == 0
        assert primary_history.rows("SELECT value FROM facts") == [{"value": 20}]
        standalone = archive_read_repository._connect(pooled=False)
        assert isinstance(standalone, sqlite3.Connection) and standalone is not driver
        standalone.close()
    finally:
        await owner.dispose()
    assert owner.sync_engine not in _pools


@pytest.mark.asyncio
async def test_standings_returns_lease_on_success_and_invalid_source_row(database, monkeypatch):
    from bot.analytics.rules.standings_history import get_historical_standings
    from bot.database import session

    _, path = database
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("""CREATE TABLE historical_standings (
            season TEXT, conference TEXT, rank INTEGER, team_id, team_name TEXT,
            abbreviation TEXT, wins INTEGER, losses INTEGER, win_pct REAL,
            games_back TEXT, streak TEXT, l10 TEXT, points_pg REAL, opp_points_pg REAL)""")
        writer.execute("INSERT INTO historical_standings VALUES "
                       "('1984-85','East',1,42,'Source Team','SRC',63,19,0.768,'0','W1','8-2',114,108)")
        writer.commit()
    owner = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    monkeypatch.setattr(session, "engine", owner)
    try:
        result = get_historical_standings("1984-85")
        assert result.east[0].team_id == 42 and result.east[0].wins == 63
        pool = _pools[owner.sync_engine][0].pool
        assert pool.checkedout() == 0 and pool.checkedin() == 1
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE historical_standings SET wins=64")
            writer.commit()
        assert get_historical_standings("1984-85").east[0].wins == 64
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE historical_standings SET team_id='invalid'")
            writer.commit()
        assert get_historical_standings("1984-85") is None
        assert pool.checkedout() == 0
    finally:
        await owner.dispose()


def test_return_rolls_back_explicit_read_snapshot(database):
    owner, path = database
    reader = open_archive_reader(owner, path)
    reader.execute("BEGIN")
    assert reader.execute("SELECT value FROM facts").fetchone()[0] == 10
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("UPDATE facts SET value=30")
        writer.commit()
    assert reader.execute("SELECT value FROM facts").fetchone()[0] == 10
    reader.close()
    fresh = open_archive_reader(owner, path)
    try:
        assert not fresh.in_transaction
        assert fresh.execute("SELECT value FROM facts").fetchone()[0] == 30
    finally:
        fresh.close()


def test_threads_hold_exclusive_leases(database):
    owner, path = database
    barrier = Barrier(8)
    gate = Lock()
    active = set()
    drivers = set()

    def read(number):
        connection = open_archive_reader(owner, path)
        identity = id(connection.driver_connection)
        try:
            with gate:
                assert identity not in active
                active.add(identity)
                drivers.add(identity)
            barrier.wait(timeout=5)
            return connection.execute("SELECT value FROM facts").fetchone()[0]
        finally:
            with gate:
                active.discard(identity)
            connection.close()

    with ThreadPoolExecutor(max_workers=8) as executor:
        assert list(executor.map(read, range(8))) == [10] * 8
    assert len(drivers) == 8 and not active
    assert _pools[owner][0].pool.checkedout() == 0


def test_disposal_closes_idle_files_and_next_read_can_reopen(database):
    owner, path = database
    connection = open_archive_reader(owner, path)
    driver = connection.driver_connection
    connection.close()
    owner.dispose()
    assert owner not in _pools
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        driver.execute("SELECT 1")
    connection = open_archive_reader(owner, path)
    assert connection.execute("SELECT value FROM facts").fetchone()[0] == 10
    connection.close()
    owner.dispose()
    path.unlink()  # Windows must not retain the idle pooled file handle.


def test_pool_cannot_borrow_a_different_database(database, tmp_path):
    owner, path = database
    with pytest.raises(ValueError, match="configured"):
        open_archive_reader(owner, tmp_path / "other.sqlite")
    assert owner not in _pools


def test_canonical_alias_still_belongs_to_the_same_database(database):
    owner, path = database
    directory = path.parent / "existing"
    directory.mkdir()
    alias = directory / ".." / path.name
    reader = open_archive_reader(owner, alias)
    try:
        assert reader.execute("SELECT value FROM facts").fetchone()[0] == 10
    finally:
        reader.close()
    direct = open_archive_reader(owner, path)
    try:
        assert direct.execute("PRAGMA database_list").fetchone()[2] == str(path.resolve())
    finally:
        direct.close()


def test_disposal_retires_occupied_connection_on_return(database):
    owner, path = database
    connection = open_archive_reader(owner, path)
    driver = connection.driver_connection
    owner.dispose()
    assert connection.execute("SELECT value FROM facts").fetchone()[0] == 10
    connection.close()
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        driver.execute("SELECT 1")


@pytest.mark.asyncio
async def test_nested_history_reads_share_one_lease_when_all_slots_are_occupied(database, monkeypatch):
    from bot.database import primary_history as history, session

    _, path = database
    owner = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    monkeypatch.setattr(session, "engine", owner)
    barrier = Barrier(8)

    @history.scoped_history_read
    def nested():
        return history.rows("SELECT value FROM facts")

    @history.scoped_history_read
    def read(number):
        barrier.wait(timeout=5)
        return history.rows("SELECT value FROM facts"), nested()

    try:
        with ThreadPoolExecutor(max_workers=8) as executor:
            assert list(executor.map(read, range(8))) == [([{"value": 10}], [{"value": 10}])] * 8
        assert _pools[owner.sync_engine][0].pool.checkedout() == 0
    finally:
        await owner.dispose()
    assert owner.sync_engine not in _pools


@pytest.mark.asyncio
async def test_external_database_reader_is_not_retained_in_primary_pool(database, monkeypatch, tmp_path):
    from bot.database import archive_read_repository, session

    _, path = database
    owner = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    monkeypatch.setattr(session, "engine", owner)
    external = tmp_path / "external.sqlite"
    with closing(sqlite3.connect(external)) as connection:
        connection.execute("CREATE TABLE facts(value INTEGER)")
        connection.commit()
    try:
        connection = archive_read_repository._connect(external, pooled=True)
        assert isinstance(connection, sqlite3.Connection)
        connection.close()
        assert owner.sync_engine not in _pools
        external.unlink()
    finally:
        await owner.dispose()
