"""Reversible coverage classification; no downloads or schema changes."""

import argparse
import asyncio
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.domain.field_coverage import field_applicability

KEYS = ("source_id", "dataset", "season_end_year", "source_league", "field_name")


def build_plan(database: Path) -> dict:
    changes = []
    counts: Counter[str] = Counter()
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        version = db.execute("PRAGMA schema_version").fetchone()[0]
        for row in db.execute("SELECT * FROM candidate_field_season_coverage"):
            after = field_applicability(
                row["field_name"],
                row["source_league"],
                row["season_end_year"],
                row["row_count"],
                row["non_null_rows"],
                row["dataset"],
            )
            counts[after] += 1
            if after != row["applicability_status"]:
                changes.append(
                    {
                        "key": {key: row[key] for key in KEYS},
                        "before": row["applicability_status"],
                        "after": after,
                        "counts": [row["row_count"], row["non_null_rows"]],
                    }
                )
    return {
        "database": str(database.resolve()),
        "schema_version": version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "rule": "field_coverage_v2_player_eras_only",
        "recording_reference": "https://www.nba.com/stats/help/faq",
        "limits": "Source presence is not verification; unknown applicability requires evidence.",
        "counts": dict(counts),
        "changes": changes,
    }


async def apply(plan: dict, rollback: bool = False) -> None:
    from bot.database.writer import AsyncDatabaseWriter
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    engine = create_async_engine(
        "sqlite+aiosqlite:///" + Path(plan["database"]).as_posix()
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    writer_queue = AsyncDatabaseWriter(factory)
    writer_queue.start()
    predicate = " AND ".join(f"{key}=:{key}" for key in KEYS)
    changes = list(reversed(plan["changes"])) if rollback else plan["changes"]
    try:
        async with factory():
            for offset in range(0, len(changes), 500):
                batch = changes[offset : offset + 500]

                async def mutate(writer):
                    version = (
                        await writer.execute(text("PRAGMA schema_version"))
                    ).scalar_one()
                    if version != plan["schema_version"]:
                        raise ValueError("Schema changed; rebuild coverage journal")
                    for change in batch:
                        key = change["key"]
                        found = (
                            await writer.execute(
                                text(
                                    "SELECT applicability_status,row_count,non_null_rows FROM candidate_field_season_coverage WHERE "
                                    + predicate
                                ),
                                key,
                            )
                        ).one()
                        before, after = (
                            (change["after"], change["before"])
                            if rollback
                            else (change["before"], change["after"])
                        )
                        if list(found[1:]) != change["counts"]:
                            raise ValueError("Coverage source counts changed")
                        if found[0] == after:
                            continue
                        if found[0] != before:
                            raise ValueError("Coverage row changed")
                        await writer.execute(
                            text(
                                "UPDATE candidate_field_season_coverage SET applicability_status=:status WHERE "
                                + predicate
                            ),
                            key | {"status": after},
                        )

                await writer_queue.submit(mutate, wait=True)
    finally:
        await writer_queue.stop()
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--journal", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.rollback:
        plan = json.loads(args.journal.read_text(encoding="utf-8"))
    else:
        plan = build_plan(args.database)
        if args.journal.exists():
            raise ValueError("Refusing to overwrite rollback journal")
        args.journal.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    if args.apply or args.rollback:
        asyncio.run(apply(plan, args.rollback))
    print(
        json.dumps(
            {
                "counts": plan["counts"],
                "changes": len(plan["changes"]),
                "applied": args.apply or args.rollback,
            }
        )
    )
