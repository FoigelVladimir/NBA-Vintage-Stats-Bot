import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier, Lock

import pytest

from bot.database import archive_read_repository, primary_history as history


@pytest.fixture
def readers(tmp_path, monkeypatch):
    path = tmp_path / "history.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE facts(value INTEGER)")
        db.execute("INSERT INTO facts VALUES(42)")
        db.commit()
    connections = []
    lock = Lock()

    def connect(**kwargs):
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        with lock:
            connections.append(db)
        return db

    monkeypatch.setattr(archive_read_repository, "_connect", connect)
    return connections


def assert_closed(connection):
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")


def test_nested_queries_reuse_connection_and_next_read_opens_fresh(readers):
    @history.scoped_history_read
    def nested():
        return history.rows("SELECT value FROM facts")

    @history.scoped_history_read
    def read():
        return history.rows("SELECT value FROM facts"), nested()

    assert read() == ([{"value": 42}], [{"value": 42}])
    assert len(readers) == 1
    assert_closed(readers[0])
    assert history.rows("SELECT value FROM facts") == [{"value": 42}]
    assert len(readers) == 2
    assert_closed(readers[1])


def test_exception_closes_scope_and_does_not_leak_connection(readers):
    @history.scoped_history_read
    def read():
        history.rows("SELECT value FROM facts")
        raise RuntimeError("screen failed")

    with pytest.raises(RuntimeError, match="screen failed"):
        read()
    assert_closed(readers[0])
    assert history.rows("SELECT value FROM facts") == [{"value": 42}]
    assert len(readers) == 2
    assert_closed(readers[1])


def test_threads_have_independent_scopes(readers):
    barrier = Barrier(4)

    @history.scoped_history_read
    def read():
        barrier.wait(timeout=5)
        first = history.rows("SELECT value FROM facts")
        with history._history_read_scope():
            second = history.rows("SELECT value FROM facts")
        return first, second

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: read(), range(4)))
    assert results == [([{"value": 42}], [{"value": 42}])] * 4
    assert len(readers) == 4
    assert history.rows("SELECT value FROM facts") == [{"value": 42}]
    assert len(readers) == 5


def test_missing_database_is_checked_once_in_scope(monkeypatch):
    calls = []

    def unavailable(**kwargs):
        calls.append(1)
        return None

    monkeypatch.setattr(archive_read_repository, "_connect", unavailable)

    @history.scoped_history_read
    def read():
        return history.rows("SELECT 1"), history.rows("SELECT 2")

    assert read() == ([], [])
    assert len(calls) == 1


def test_missing_table_does_not_abort_following_query(readers):
    @history.scoped_history_read
    def read():
        return history.rows("SELECT * FROM absent_archive"), history.rows("SELECT value FROM facts")

    assert read() == ([], [{"value": 42}])
    assert len(readers) == 1
    assert_closed(readers[0])
