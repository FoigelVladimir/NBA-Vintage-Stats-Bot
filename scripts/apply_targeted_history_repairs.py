"""Two reviewed period aggregates only, after copy validation and WAL-aware backup.

Original rows remain as permanent SourceIssue evidence; George's spurious ROC
row is preserved physically and excluded from trusted reads. No mass import.
"""
import argparse
import asyncio
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))
from bot.database.models import SourceIssue, TeamSeasonAppearance
from bot.database.writer import AsyncDatabaseWriter

SOURCE_SHA = "8e5a33676661c3612bf87f185abb745254b09ab66cfee5aeccb5ae13d538c652"
REPAIRS = [
    {"player_id": 600012, "player_name": "George Mikan", "team_id": 1610612747,
     "expected_gp": 49, "expected_points": 1378, "games_played": 68,
     "points": None, "fgm": 678, "fga": 1584, "ftm": None, "fta": None,
     "source": "https://www.nba.com/lakers/history/alumni/george-mikan",
     "source_version": "observed-2026-10-06"},
    {"player_id": 77590, "player_name": "Ed Mikan", "team_id": 1610612758,
     "expected_gp": 8, "expected_points": 37, "games_played": 10,
     "points": 43, "fgm": 17, "fga": 62, "ftm": 9, "fta": 12,
     "source": "https://cdn.nba.com/teams/uploads/sites/1610612758/2025/01/2024-25-Sacramento-Kings-Media-Guide.pdf",
     "source_version": "2024-25;1950-51-table"},
]


def backup(database, directory):
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{database.stem}-before-targeted-history-{stamp}.sqlite"
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(path)) as target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("backup failed integrity check")
    return path


async def apply(database):
    engine = create_async_engine("sqlite+aiosqlite:///" + database.as_posix())
    writer = AsyncDatabaseWriter(async_sessionmaker(engine, expire_on_commit=False))
    writer.start()
    changed = []
    async def operation(session):
        for repair in REPAIRS:
            row = await session.scalar(select(TeamSeasonAppearance).where(
                TeamSeasonAppearance.season == "1950-51", TeamSeasonAppearance.season_type == "Regular Season",
                TeamSeasonAppearance.player_id == repair["player_id"], TeamSeasonAppearance.team_id == repair["team_id"]))
            if row is None or row.player_name != repair["player_name"]:
                raise ValueError("repair identity missing or changed")
            fields = ("games_played", "points", "fgm", "fga", "ftm", "fta", "source", "source_version")
            if all(getattr(row, k) == repair[k] for k in fields):
                continue
            if (row.games_played, row.points, row.source, row.source_version) != (
                    repair["expected_gp"], repair["expected_points"],
                    "kaggle:eoinamoore/PlayerStatistics.csv", "515"):
                raise ValueError("repair precondition differs; preserve user data")
            original = {column.name: getattr(row, column.name) for column in row.__table__.columns}
            original["fetched_at"] = original["fetched_at"].isoformat()
            proof = {"original_row": original, "repair": repair,
                "comparison": "exact published GP and observed shooting counts; missing values stay null",
                "independence": "George checked separately from Ed; no values copied between players"}
            issue_key = f"repair:1950-51:Regular:{row.player_id}:{row.team_id}"
            if await session.scalar(select(SourceIssue.id).where(SourceIssue.issue_key == issue_key)):
                raise ValueError("existing repair evidence conflicts")
            session.add(SourceIssue(issue_key=issue_key, source=row.source, source_sha256=SOURCE_SHA,
                evidence=proof, status="resolved", blocks_publication=False,
                recorded_at=datetime.now(timezone.utc).replace(tzinfo=None)))
            for field in fields:
                setattr(row, field, repair[field])
            row.coverage_status = "partial"  # aggregate reference does not certify underlying game catalog
            row.fetched_at = datetime.now(timezone.utc).replace(tzinfo=None)
            changed.append(issue_key)
    try:
        # This command must report transaction failures, not just queue acceptance.
        await writer.submit(operation, wait=True)
    finally:
        await writer.stop()
        await engine.dispose()
    return changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup-dir", type=Path)
    args = parser.parse_args()
    database = args.database.resolve(strict=True)
    if args.apply:
        if args.backup_dir is None:
            parser.error("--apply requires --backup-dir")
        saved = backup(database, args.backup_dir)
        changed = asyncio.run(apply(database))
        print(json.dumps({"changed": changed, "backup": str(saved)}, ensure_ascii=False))
    else:
        print(json.dumps({"mode": "dry-run", "repairs": REPAIRS}, ensure_ascii=False))


if __name__ == "__main__":
    main()
