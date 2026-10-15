import sqlite3
from contextlib import closing
from functools import lru_cache

import pytest
from sqlalchemy import create_engine

from bot.database import archive_read_repository, season_benchmarks
from bot.database.season_benchmark_generations import (
    BENCHMARK_TABLES, benchmark_revision, ensure_benchmark_generations, trigger_name,
)


@pytest.fixture
def benchmark_db(tmp_path):
    path = tmp_path / "benchmarks.sqlite"
    engine = create_engine("sqlite:///" + path.as_posix())
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        connection.exec_driver_sql("CREATE TABLE unrelated_jobs (id INTEGER, state TEXT)")
        connection.exec_driver_sql("INSERT INTO unrelated_jobs VALUES (1,'pending')")
        for table, column in BENCHMARK_TABLES.items():
            connection.exec_driver_sql(f'CREATE TABLE "{table}" (id INTEGER PRIMARY KEY, "{column}" INTEGER, value REAL)')
        ensure_benchmark_generations(connection)
        for table, column in BENCHMARK_TABLES.items():
            connection.exec_driver_sql(f'INSERT INTO "{table}" VALUES (1,2016,10)')
    try:
        yield engine, path
    finally:
        engine.dispose()


def revision(path, year=2016):
    with closing(sqlite3.connect(path)) as connection:
        return benchmark_revision(connection, year)


def install_calculation(monkeypatch, path):
    calls = []

    @lru_cache(maxsize=160)
    def calculate(uri, version, year):
        calls.append((version, year))
        with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as connection:
            value = connection.execute("SELECT sum(value) FROM candidate_player_season_stats WHERE season_end_year=?", (year,)).fetchone()[0]
        return {"player": "PG"}, {"league": {"PTS": value}, "PG": {"PTS": value}}

    monkeypatch.setattr(archive_read_repository, "_database_path", lambda: path)
    monkeypatch.setattr(archive_read_repository, "_bref_player_id", lambda *args: "player")
    monkeypatch.setattr(season_benchmarks, "_season_cached", calculate)
    return calls


def test_unrelated_writes_and_checkpoints_keep_cached_cohort(benchmark_db, monkeypatch):
    engine, path = benchmark_db
    calls = install_calculation(monkeypatch, path)
    before = season_benchmarks.get_season_context(1, "2015-16")
    key = revision(path)
    for number in range(5):
        with engine.begin() as connection:
            connection.exec_driver_sql("UPDATE unrelated_jobs SET state=?", (str(number),))
        with closing(sqlite3.connect(path)) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        assert revision(path) == key
        assert season_benchmarks.get_season_context(1, "2015-16") == before
    assert len(calls) == 1
    with engine.begin() as connection:
        connection.exec_driver_sql("UPDATE candidate_player_season_stats SET value=25 WHERE id=1")
    after = season_benchmarks.get_season_context(1, "2015-16")
    assert after["benchmarks"]["PTS"]["league"] == 25
    assert before["benchmarks"]["PTS"]["league"] == 10
    assert len(calls) == 2


@pytest.mark.parametrize("table,column", BENCHMARK_TABLES.items())
@pytest.mark.parametrize("event", ["insert", "update", "delete"])
def test_every_cohort_input_invalidates_its_season_only(benchmark_db, table, column, event):
    engine, path = benchmark_db
    before, other = revision(path), revision(path, 2017)
    with engine.begin() as connection:
        if event == "insert":
            connection.exec_driver_sql(f'INSERT INTO "{table}" VALUES (2,2016,20)')
        elif event == "update":
            connection.exec_driver_sql(f'UPDATE "{table}" SET value=20 WHERE id=1')
        else:
            connection.exec_driver_sql(f'DELETE FROM "{table}" WHERE id=1')
    assert revision(path) != before
    assert revision(path, 2017) == other


@pytest.mark.parametrize("table,column", BENCHMARK_TABLES.items())
def test_moving_record_invalidates_old_and_new_seasons(benchmark_db, table, column):
    engine, path = benchmark_db
    old, new = revision(path), revision(path, 2017)
    with engine.begin() as connection:
        connection.exec_driver_sql(f'UPDATE "{table}" SET "{column}"=2017 WHERE id=1')
    assert revision(path) != old
    assert revision(path, 2017) != new


def test_rolled_back_stats_do_not_poison_cache(benchmark_db, monkeypatch):
    engine, path = benchmark_db
    calls = install_calculation(monkeypatch, path)
    before = season_benchmarks.get_season_context(1, "2015-16")
    key = revision(path)
    with pytest.raises(RuntimeError):
        with engine.begin() as connection:
            connection.exec_driver_sql("UPDATE candidate_player_season_stats SET value=99")
            raise RuntimeError("publication failed")
    assert revision(path) == key
    assert season_benchmarks.get_season_context(1, "2015-16") == before
    assert len(calls) == 1


def test_missing_trigger_disables_cache_and_startup_repairs_it(benchmark_db):
    engine, path = benchmark_db
    with engine.begin() as connection:
        connection.exec_driver_sql(f'DROP TRIGGER "{trigger_name("bref_advanced", "update")}"')
    before = revision(path)
    assert before[0] == "uncached"
    with engine.begin() as connection:
        connection.exec_driver_sql("UPDATE bref_advanced SET value=88")
    assert revision(path) != before
    with engine.begin() as connection:
        ensure_benchmark_generations(connection)
        ensure_benchmark_generations(connection)
    assert revision(path)[0] == "generation"


def test_late_archive_input_requires_triggers_before_cached_use(tmp_path):
    path = tmp_path / "late.sqlite"
    engine = create_engine("sqlite:///" + path.as_posix())
    try:
        with engine.begin() as connection:
            ensure_benchmark_generations(connection)
        assert revision(path)[0] == "generation"
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE bref_advanced (season TEXT, value REAL)")
        assert revision(path)[0] == "uncached"
        with engine.begin() as connection:
            ensure_benchmark_generations(connection)
            connection.exec_driver_sql("INSERT INTO bref_advanced VALUES ('2016',10)")
        assert revision(path)[0] == "generation"
    finally:
        engine.dispose()
