"""Addressed archive repairs; default is dry-run, no polling or durable jobs.

The JSON change set is machine evidence and a row-level rollback journal, not
a database copy. Apply/rollback compare complete rows before a short transaction.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bot.database.archive_identity import resolve_archive_player_id as resolve_player

KEYS = {
    "historical_honors_rosters": ("id",),
    "archive_all_star_selections": ("season", "team_name", "player_name"),
    "historical_champion_rosters": ("season", "player_id"),
    "section_import_evidence": ("target_table", "target_key", "field"),
    "section_import_coverage": ("section", "season"),
    "section_import_issues": ("section", "season", "source_key", "reason"),
}




def build_plan(database: Path, champions: list[dict] = ()) -> dict:
    changes, unresolved = [], []
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        schema = db.execute("PRAGMA schema_version").fetchone()[0]

        def add(table, after):
            key = {k: after[k] for k in KEYS[table]}
            old = db.execute(f'SELECT * FROM "{table}" WHERE ' + ' AND '.join(f'"{k}"=?' for k in key), tuple(key.values())).fetchone()
            before = dict(old) if old else None
            if before == after:
                return
            changes.append(dict(table=table, key=key, before=before, after=after))

        def evidence(table, key, field, value, source, rule):
            add("section_import_evidence", dict(target_table=table, target_key=key,
                field=field, value_json=json.dumps(value, ensure_ascii=False),
                source_table=source["source_table"], source_rows_json=source["source_rows_json"],
                source_file=source["source_file"], source_sha256=source["source_sha256"], rule=rule))

        affected = set()
        for table, fields, source_table in (
            ("historical_honors_rosters", ("award_type", "season", "team_num", "player_name"), "bref_end_of_season_teams"),
            ("archive_all_star_selections", ("season", "team_name", "player_name"), "bref_all_star_selections"),
        ):
            repaired_keys = {r[0] for r in db.execute("SELECT target_key FROM section_import_evidence WHERE target_table=? AND field='player_id' AND rule LIKE 'explicit source selection ID;%'", (table,))}
            for raw in db.execute(f'SELECT * FROM "{table}"').fetchall():
                row = dict(raw)
                key = "|".join(str(row[k]) for k in fields)
                if row["player_id"] and key not in repaired_keys:
                    continue
                refs = db.execute("SELECT * FROM section_import_evidence WHERE target_table=? AND target_key=? AND source_table=?", (table, key, source_table)).fetchall()
                ids = {i for ref in refs for i in json.loads(ref["source_rows_json"])}
                sources = [db.execute(f'SELECT * FROM "{source_table}" WHERE source_row=?', (i,)).fetchone() for i in ids]
                sources = [r for r in sources if r is not None]
                brefs = {r["player_id"] for r in sources if int(r["season"]) == int(row["season"][:4])+1 and r["player"] == row["player_name"]}
                if len(brefs) != 1 or not refs:
                    unresolved.append(dict(table=table, key=key, reason="source identity ambiguous or missing"))
                    continue
                row["player_id"] = resolve_player(db, next(iter(brefs)))
                add(table, row)
                evidence(table, key, "player_id", row["player_id"], refs[0],
                         "explicit source selection ID; independently verified NBA link or stable source-qualified identity; no game participation inferred")
                affected.add((row.get("award_type", "all_star"), row["season"]))
                section = row.get("award_type", "all_star")
                issue = db.execute("SELECT * FROM section_import_issues WHERE section=? AND season=? AND source_key=? AND reason='selection_known_player_link_unresolved'", (section, row["season"], next(iter(brefs)))).fetchone()
                if issue:
                    before = dict(issue)
                    changes.append(dict(table="section_import_issues", key={k: before[k] for k in KEYS["section_import_issues"]}, before=before, after=None))

        for section, season in sorted(affected):
            old = db.execute("SELECT * FROM section_import_coverage WHERE section=? AND season=?", (section, season)).fetchone()
            if old:
                table = "archive_all_star_selections" if section == "all_star" else "historical_honors_rosters"
                args = (season,) if section == "all_star" else (season, section)
                predicate = "season=?" if section == "all_star" else "season=? AND award_type=?"
                rows = db.execute(f'SELECT * FROM "{table}" WHERE {predicate}', args).fetchall()
                fixed = {tuple(change["key"].values()) for change in changes if change["table"] == table}
                missing = sum(not r["player_id"] and tuple(r[k] for k in KEYS[table]) not in fixed for r in rows)
                after = dict(old)
                after.update(imported_rows=len(rows), unresolved_rows=missing,
                             status="complete" if not missing and len(rows) == old["source_rows"] else "partial")
                add("section_import_coverage", after)

        for item in champions:
            season = item["season"]
            final = db.execute("SELECT * FROM archive_official_finals WHERE season=? AND status='accepted'", (season,)).fetchone()
            if final is None or final["champion_name"] != item["team_name"]:
                raise ValueError("champion evidence disagrees with accepted final")
            source = dict(source_table="verified_champion_source", source_rows_json=json.dumps([item["source_url"], item["page"]]),
                          source_file=item["source_file"], source_sha256=item["source_sha256"])
            artifact = Path(item["source_file"])
            if hashlib.sha256(artifact.read_bytes()).hexdigest() != item["source_sha256"]:
                raise ValueError("champion source artifact changed")
            for member in item["players"]:
                bref = member["bref_player_id"]
                pid = resolve_player(db, bref)
                identity = db.execute("SELECT * FROM candidate_player WHERE bref_player_id=?", (bref,)).fetchone()
                if identity["full_name"] != member["player_name"]:
                    raise ValueError("source player name mismatch")
                # The named primary evidence, not season membership, proves this
                # record. Membership only rejects a wrong season/team mapping.
                appeared = db.execute("SELECT 1 FROM candidate_player_season_stats s JOIN archive_team_season_identity t ON t.season=? AND t.team_tricode=s.team_code WHERE s.bref_player_id=? AND s.season_end_year=? AND t.team_id=?", (season, bref, int(season[:4])+1, final["champion_team_id"])).fetchone()
                if not appeared:
                    raise ValueError("champion subject has no matching dated club appearance")
                row = dict(season=season, champion_year=str(int(season[:4])+1), team_id=final["champion_team_id"],
                           team_name=final["champion_name"], player_id=pid, player_name=identity["full_name"])
                old = db.execute("SELECT * FROM historical_champion_rosters WHERE season=? AND player_id=?", (season, pid)).fetchone()
                if old:
                    if old["team_id"] != row["team_id"]:
                        raise ValueError("champion affiliation conflict")
                    continue
                # Preserve schema-generated IDs in the rollback journal after apply.
                add("historical_champion_rosters", row)
                key = season + "|" + str(pid)
                for field in ("player_id", "team_id", "player_name"):
                    evidence("historical_champion_rosters", key, field, row[field], source,
                             item["rule"] + "; confirmed named members only; not a complete roster or proof of ring receipt")
            count = db.execute("SELECT count(*) FROM historical_champion_rosters WHERE season=?", (season,)).fetchone()[0]
            inserted = sum(c["table"] == "historical_champion_rosters" and c["key"]["season"] == season for c in changes)
            add("section_import_coverage", dict(section="champion_named_players", season=season,
                source_rows=len(item["players"]), imported_rows=count+inserted, unresolved_rows=0, status="partial_roster"))
    return dict(database=str(database.resolve()), schema_version=schema, created_at=datetime.now(timezone.utc).isoformat(), changes=changes, unresolved=unresolved)


async def apply_plan(plan: dict, *, rollback=False):
    from bot.database.write_operations import write_transaction
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    database = Path(plan["database"]).resolve(strict=True)
    engine = create_async_engine("sqlite+aiosqlite:///" + database.as_posix(), connect_args={"timeout": 5})
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            async def mutate(write_session):
                await write_session.execute(text("BEGIN IMMEDIATE"))
                version = (await write_session.execute(text("PRAGMA schema_version"))).scalar_one()
                if version != plan["schema_version"]:
                    raise ValueError("schema changed; rebuild plan")
                changes = reversed(plan["changes"]) if rollback else plan["changes"]
                for change in changes:
                    table, key = change["table"], change["key"]
                    if table not in KEYS or tuple(key) != KEYS[table]:
                        raise ValueError("unexpected repair table/key")
                    predicate = " AND ".join(f'"{k}"=:key_{k}' for k in key)
                    params = {"key_"+k: v for k, v in key.items()}
                    found = (await write_session.execute(text(f'SELECT * FROM "{table}" WHERE {predicate}'), params)).mappings().first()
                    found = dict(found) if found else None
                    before, after = (change["after"], change["before"]) if rollback else (change["before"], change["after"])
                    def equal(expected):
                        return found is None if expected is None else found is not None and all(found.get(k) == v for k, v in expected.items())
                    if equal(after):
                        continue
                    if not equal(before):
                        raise ValueError("row changed; refusing mixed repair: " + table + "/" + str(key))
                    if after is None:
                        await write_session.execute(text(f'DELETE FROM "{table}" WHERE {predicate}'), params)
                    elif before is None:
                        columns = ",".join(f'"{k}"' for k in after)
                        values = ",".join(":"+k for k in after)
                        await write_session.execute(text(f'INSERT INTO "{table}" ({columns}) VALUES ({values})'), after)
                    else:
                        assignments = ",".join(f'"{k}"=:value_{k}' for k in after if k not in key)
                        await write_session.execute(text(f'UPDATE "{table}" SET {assignments} WHERE {predicate}'),
                                                    params | {"value_"+k: v for k,v in after.items() if k not in key})
            await write_transaction(session, mutate)
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--champions", type=Path)
    parser.add_argument("--journal", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.rollback:
        plan = json.loads(args.journal.read_text(encoding="utf-8"))
        asyncio.run(apply_plan(plan, rollback=True))
    else:
        champions = json.loads(args.champions.read_text(encoding="utf-8")) if args.champions else []
        plan = build_plan(args.database, champions)
        if args.journal.exists():
            raise ValueError("refusing to overwrite rollback journal")
        args.journal.parent.mkdir(parents=True, exist_ok=True)
        args.journal.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        if args.apply:
            asyncio.run(apply_plan(plan))
    print(json.dumps({"changes": len(plan["changes"]), "unresolved": plan["unresolved"], "applied": args.apply or args.rollback}))


if __name__ == "__main__":
    main()
