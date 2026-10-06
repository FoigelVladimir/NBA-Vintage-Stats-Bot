"""Add local-sync tables to an explicit SQLite database, with an online WAL-aware backup.

Default is inspection only. --apply requires --backup-dir. This script never starts
the application or polling and does not modify existing statistics or membership.
"""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys

from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.database.models import DataSnapshot, SourceIssue, SyncJob  # noqa: E402

TABLES = (DataSnapshot.__table__, SyncJob.__table__, SourceIssue.__table__)


def inspect(path: Path) -> dict:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        actual = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        invalid = []
        for table in TABLES:
            if table.name in actual:
                columns = {row[1] for row in db.execute(f"PRAGMA table_info({table.name})")}
                if not set(table.columns.keys()).issubset(columns):
                    invalid.append(table.name)
        return {"present": [table.name for table in TABLES if table.name in actual],
                "missing": [table.name for table in TABLES if table.name not in actual],
                "incompatible": invalid, "quick_check": db.execute("PRAGMA quick_check").fetchone()[0]}


def migrate(path: Path, backup_dir: Path) -> dict:
    state = inspect(path)
    if state["quick_check"] != "ok" or state["incompatible"]:
        raise ValueError("input database is corrupt or has incompatible sync tables")
    if not state["missing"]:
        return {**state, "applied": False, "backup": None}
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = backup_dir / f"{path.stem}-before-local-sync-{stamp}.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as old:
        with closing(sqlite3.connect(backup)) as saved:
            old.backup(saved)
            if saved.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("backup integrity check failed")
    engine = create_engine("sqlite:///" + path.as_posix())
    try:
        with engine.begin() as connection:
            # Explicit BEGIN makes DDL transactional even with sqlite3's legacy mode.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            for table in TABLES:
                table.create(connection, checkfirst=True)
    finally:
        engine.dispose()
    state = inspect(path)
    if state["missing"] or state["incompatible"] or state["quick_check"] != "ok":
        raise ValueError(f"post-migration check failed; verified backup: {backup}")
    return {**state, "applied": True, "backup": str(backup)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup-dir", type=Path)
    options = parser.parse_args()
    path = options.database.resolve(strict=True)
    if options.apply and options.backup_dir is None:
        parser.error("--apply requires --backup-dir")
    print(migrate(path, options.backup_dir) if options.apply else inspect(path))


if __name__ == "__main__":
    main()
