"""Plan, apply, or roll back addressed source-backed historical repairs.

Stop the production writer and verify a backup before --apply/--rollback.
No schema changes, network requests, polling, or mass reimport.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.database.history_repair import KEYS, build_history_plan
from bot.database.writer import AsyncDatabaseWriter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def apply(plan: dict[str, Any], *, rollback: bool = False) -> None:
    database = Path(plan["database"]).resolve(strict=True)
    engine = create_async_engine("sqlite+aiosqlite:///" + database.as_posix(), pool_size=1, max_overflow=0)
    writer = AsyncDatabaseWriter(async_sessionmaker(engine, expire_on_commit=False))
    writer.start()
    changes = list(reversed(plan["changes"])) if rollback else plan["changes"]
    groups: dict[str, list[dict[str, Any]]] = {}
    for index, change in enumerate(changes):
        row = change["after"] or change["before"]
        table = change["table"]
        if table == "section_import_evidence":
            token = row["target_table"] + "/" + row["target_key"]
        elif table in ("team_ratings", "historical_standings"):
            token = table + "/" + row["season"] + "|" + str(row["team_id"])
        elif table == "team_season_appearances":
            token = table + "/" + row["season"] + "|" + row["season_type"] + "|" + str(row["team_id"]) + "|" + str(row["player_id"])
        elif table == "archive_team_season_identity":
            token = table + "/" + row["season"] + "|" + row["team_tricode"]
        else:
            token = "other/" + str(index)
        groups.setdefault(change.get("group", token), []).append(change)
    portions: list[list[dict[str, Any]]] = []
    portion: list[dict[str, Any]] = []
    for group in groups.values():
        if portion and len(portion) + len(group) > 100:
            portions.append(portion)
            portion = []
        portion.extend(group)
    if portion:
        portions.append(portion)
    try:
        # One short FIFO transaction per bounded portion; the persistent journal
        # allows rollback after cancellation or a failed later portion.
        for portion in portions:

            async def mutate(session: Any) -> None:
                await session.execute(text("BEGIN IMMEDIATE"))
                if (await session.execute(text("PRAGMA schema_version"))).scalar_one() != plan["schema_version"]:
                    raise ValueError("schema changed; rebuild repair plan")
                for change in portion:
                    table, key = change["table"], change["key"]
                    if table not in KEYS or tuple(key) != KEYS[table]:
                        raise ValueError("unexpected repair table or key")
                    predicate = " AND ".join(f'"{k}"=:k_{k}' for k in key)
                    params = {"k_" + k: v for k, v in key.items()}
                    found = (await session.execute(text(f'SELECT * FROM "{table}" WHERE {predicate}'), params)).mappings().first()
                    actual = dict(found) if found else None
                    before, after = (change["after"], change["before"]) if rollback else (change["before"], change["after"])
                    if actual == after:
                        continue
                    if actual != before:
                        raise ValueError("row changed; refusing repair: " + table + "/" + str(key))
                    if after is None:
                        await session.execute(text(f'DELETE FROM "{table}" WHERE {predicate}'), params)
                    elif before is None:
                        columns = ",".join(f'"{k}"' for k in after)
                        values = ",".join(":" + k for k in after)
                        await session.execute(text(f'INSERT INTO "{table}" ({columns}) VALUES ({values})'), after)
                    else:
                        assignments = ",".join(f'"{k}"=:v_{k}' for k in after if k not in key)
                        await session.execute(text(f'UPDATE "{table}" SET {assignments} WHERE {predicate}'), params | {"v_" + k: v for k, v in after.items() if k not in key})
            await writer.submit(mutate, wait=True)
    finally:
        await writer.stop()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--cities", type=Path)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.apply and args.rollback:
        parser.error("apply and rollback are mutually exclusive")
    if args.apply or args.rollback:
        plan = json.loads(args.journal.read_text(encoding="utf-8"))
        asyncio.run(apply(plan, rollback=args.rollback))
    else:
        if args.database is None or args.journal.exists():
            parser.error("database required; refusing to replace an existing journal")
        cities = json.loads(args.cities.read_text(encoding="utf-8")) if args.cities else None
        plan = build_history_plan(args.database, cities)
        args.journal.parent.mkdir(parents=True, exist_ok=True)
        args.journal.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"changes": len(plan["changes"]), "remaining": len(plan["unresolved"]), "applied": args.apply, "rollback": args.rollback}))


if __name__ == "__main__":
    main()
