"""Import audited season appearances through one atomic SQLite writer transaction."""
from __future__ import annotations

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

from bot.database.models import TeamRosterSnapshot, TeamSeasonAppearance  # noqa: E402
from bot.database.writer import AsyncDatabaseWriter  # noqa: E402
from bot.schemas.team import TeamSeasonAppearanceDTO  # noqa: E402

STAGED = ROOT / "nba_bot/data/staging/eoinamoore-v515-season-appearances.jsonl"
PLAN = ROOT / "docs/player_season_import_plan.json"
KEYS = ("season", "season_type", "team_id", "player_id")


def staged_rows() -> tuple[list[dict], dict]:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    if plan["version"] != 515 or plan["source_sha256"] != "8e5a33676661c3612bf87f185abb745254b09ab66cfee5aeccb5ae13d538c652":
        raise ValueError("Import plan has unexpected provenance")
    digest = hashlib.sha256()
    with STAGED.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if plan.get("staged_sha256") != digest.hexdigest():
        raise ValueError("Staged import hash disagrees with audited plan")
    records = []
    seen = set()
    with STAGED.open(encoding="utf-8") as source:
        for line in source:
            dto = TeamSeasonAppearanceDTO.model_validate_json(line)
            key = tuple(getattr(dto, field) for field in KEYS)
            if key in seen:
                raise ValueError(f"Duplicate staged season appearance: {key}")
            seen.add(key)
            item = dto.model_dump()
            item["fetched_at"] = dto.fetched_at.astimezone(timezone.utc).replace(tzinfo=None)
            records.append(item)
    if len(records) != plan["staged_rows"] or not records:
        raise ValueError("Staged row count disagrees with audited plan")
    return records, plan


def backup_sqlite(database: Path, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = (directory / f"{database.stem}-before-seasons-{stamp}.sqlite").resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)
    with closing(sqlite3.connect(destination.as_uri() + "?mode=ro", uri=True)) as check:
        if check.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Season import backup failed integrity check")
    return destination


async def import_rows(database: Path, records: list[dict]) -> tuple[int, int]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
    maker = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(maker)
    writer.start()
    inserted = 0
    existing_count = 0

    async def operation(session):
        nonlocal inserted, existing_count
        await session.run_sync(lambda sync: TeamSeasonAppearance.__table__.create(sync.connection(), checkfirst=True))
        await session.run_sync(lambda sync: TeamRosterSnapshot.__table__.create(sync.connection(), checkfirst=True))
        current = (await session.execute(select(TeamSeasonAppearance))).scalars().all()
        existing = {tuple(getattr(row, field) for field in KEYS): row for row in current}
        existing_count = len(existing)
        new = []
        for item in records:
            key = tuple(item[field] for field in KEYS)
            previous = existing.get(key)
            if previous is None:
                new.append(item)
                continue
            if any(getattr(previous, field) != value for field, value in item.items() if field != "fetched_at"):
                raise ValueError(f"Existing season appearance conflicts with source: {key}")
        for offset in range(0, len(new), 500):
            await session.execute(TeamSeasonAppearance.__table__.insert(), new[offset:offset + 500])
        inserted = len(new)

    try:
        await writer.submit(operation, wait=True)
        return inserted, existing_count
    finally:
        await writer.stop()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--backup-directory", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    arguments = parser.parse_args()
    database = arguments.database.resolve(strict=True)
    records, plan = staged_rows()
    report = {"planned_rows": len(records), "seasons": len(plan["seasons"]),
              "competitions": plan["competition_counts"]}
    if arguments.apply:
        report["backup"] = str(backup_sqlite(database, arguments.backup_directory))
        report["inserted"], report["existing"] = asyncio.run(import_rows(database, records))
    else:
        report["status"] = "dry_run"
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
