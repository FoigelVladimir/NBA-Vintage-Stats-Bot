"""Transactional per-season invalidation, independent of unrelated WAL writes."""

import sqlite3
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.pool import PoolProxiedConnection
from collections.abc import Hashable

from sqlalchemy.engine import Connection

BENCHMARK_TABLES = {
    "candidate_player_season_stats": "season_end_year",
    "bref_player_season_info": "season",
    "bref_advanced": "season",
    "bref_player_play_by_play": "season",
}


def trigger_name(table: str, event: str) -> str:
    return f"runtime_benchmark_v1_{table}_{event}"


def ensure_benchmark_generations(connection: Connection) -> None:
    connection.exec_driver_sql(
        "CREATE TABLE IF NOT EXISTS season_benchmark_generations "
        "(season_end_year INTEGER PRIMARY KEY, generation INTEGER NOT NULL)"
    )
    for table, column in BENCHMARK_TABLES.items():
        columns = {row[1] for row in connection.exec_driver_sql(f'PRAGMA table_info("{table}")')}
        if column not in columns:
            continue
        for event, aliases in (("insert", ("NEW",)), ("delete", ("OLD",)), ("update", ("OLD", "NEW"))):
            changes = []
            for alias in aliases:
                year = f'CAST({alias}."{column}" AS INTEGER)'
                changes.append(
                    "INSERT INTO season_benchmark_generations(season_end_year,generation) "
                    f"SELECT {year},1 WHERE {year}>0 "
                    "ON CONFLICT(season_end_year) DO UPDATE SET generation=generation+1;"
                )
            connection.exec_driver_sql(
                f'CREATE TRIGGER IF NOT EXISTS "{trigger_name(table, event)}" '
                f'AFTER {event.upper()} ON "{table}" BEGIN {" ".join(changes)} END'
            )


def benchmark_revision(connection: "sqlite3.Connection | PoolProxiedConnection", year: int) -> tuple[Hashable, ...]:
    """Use generations only when every present input table has all its triggers.

    Unprepared/legacy databases compute fresh instead of trusting file mtimes.
    Schema version also invalidates on a later imported table or changed DDL.
    """
    candidates = ("season_benchmark_generations", *BENCHMARK_TABLES,
                  *(trigger_name(table, event) for table in BENCHMARK_TABLES
                    for event in ("insert", "update", "delete")))
    names = {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','trigger') "
        f"AND name IN ({','.join('?' for _ in candidates)})", candidates,
    )}
    covered = "season_benchmark_generations" in names and all(
        all(trigger_name(table, event) in names for event in ("insert", "update", "delete"))
        for table in BENCHMARK_TABLES if table in names
    )
    schema = int(connection.execute("PRAGMA schema_version").fetchone()[0])
    if covered:
        row = connection.execute(
            "SELECT generation FROM season_benchmark_generations WHERE season_end_year=?", (year,)
        ).fetchone()
        return ("generation", schema, int(row[0]) if row else 0)
    return ("uncached", schema, object())
