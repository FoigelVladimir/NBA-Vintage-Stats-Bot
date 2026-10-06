"""Import audited retired-player career totals through the SQLite writer."""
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

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))

from bot.database.models import Player  # noqa: E402
from bot.database.writer import AsyncDatabaseWriter  # noqa: E402

SOURCE = ROOT / "nba_bot/data/staging/sumitrodatta-v56-Player-Totals.csv"
AUDIT = ROOT / "docs/career_source_audit.json"
SOURCE_SHA256 = "1c081cd7f9c694755ea2210c3426e709540afedc31c1bf781456f3df4b7582b2"
FIELDS = ("gp_career", "pts_career", "reb_career", "ast_career", "fg_pct", "fg3_pct", "ft_pct")
TEMPLATE = {"gp_career": 50, "pts_career": 500, "reb_career": 200, "ast_career": 100}


def validate_audit() -> list[dict]:
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    if digest != SOURCE_SHA256:
        raise ValueError(f"Career source SHA-256 mismatch: {digest}")
    report = json.loads(AUDIT.read_text(encoding="utf-8"))
    if (report.get("source_sha256") != SOURCE_SHA256 or report.get("version") != 56
            or report.get("license") != "CC0: Public Domain"
            or report.get("source_file") != "Player Totals.csv"):
        raise ValueError("Career audit provenance does not match the pinned source")
    candidates = report.get("candidate_updates")
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Career audit has no candidate updates")
    seen = set()
    for row in candidates:
        if row.get("league") != "NBA" or int(row.get("source_seasons", 0)) <= 0:
            raise ValueError("Career audit contains an invalid league or season count")
        if row["player_id"] in seen:
            raise ValueError("Career audit contains duplicate local player IDs")
        seen.add(row["player_id"])
        if row["gp_career"] is None or row["gp_career"] <= 0:
            raise ValueError("Career audit contains missing/nonpositive game totals")
        for made, attempts in (("fgm", "fga"), ("fg3m", "fg3a"), ("ftm", "fta")):
            if row[made] is not None and row[attempts] is not None and row[made] > row[attempts]:
                raise ValueError("Career shooting totals are impossible")
    return candidates


def backup_sqlite(database: Path, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = (directory / f"{database.stem}-before-careers-{stamp}.sqlite").resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)
    with closing(sqlite3.connect(destination.as_uri() + "?mode=ro", uri=True)) as check:
        if check.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Career import backup failed integrity check")
    return destination


def merged_values(player: Player, row: dict) -> dict:
    values = {field: row.get(field) for field in FIELDS}
    legacy_template = all(getattr(player, field) == value for field, value in TEMPLATE.items())
    count_fields = ("gp_career", "pts_career", "reb_career", "ast_career")
    for field in count_fields:
        old, new = getattr(player, field), values[field]
        if old is not None and not legacy_template and new is not None and abs(float(old) - float(new)) > 0.01:
            raise ValueError(f"{row['player_id']} {row['name']}: conflicting {field}")
        if old is not None and not legacy_template:
            values[field] = old
    for field in ("fg_pct", "fg3_pct", "ft_pct"):
        old, new = getattr(player, field), values[field]
        if old is not None and new is not None and abs(float(old) - float(new)) > 0.0015:
            raise ValueError(f"{row['player_id']} {row['name']}: conflicting {field}")
        if old is not None:
            values[field] = old
    if values["gp_career"] is None or values["gp_career"] <= 0:
        raise ValueError(f"{row['player_id']} {row['name']}: no confirmed GP")
    return values


async def apply_candidates(database: Path, candidates: list[dict]) -> tuple[int, int]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
    maker = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(maker)
    writer.start()
    updated = unchanged = 0

    async def operation(session):
        nonlocal updated, unchanged
        for offset in range(0, len(candidates), 250):
            batch = candidates[offset:offset + 250]
            ids = [row["player_id"] for row in batch]
            players = (await session.execute(select(Player).where(Player.id.in_(ids)))).scalars().all()
            by_id = {player.id: player for player in players}
            if len(by_id) != len(batch):
                raise ValueError("Career audit references missing local player identities")
            mappings = []
            for row in batch:
                player = by_id[row["player_id"]]
                if player.full_name != row["name"] or player.is_active:
                    raise ValueError(f"Career identity/status changed for player {row['player_id']}")
                values = merged_values(player, row)
                source_row = {
                    "GP": values["gp_career"], "PTS": values["pts_career"],
                    "REB": values["reb_career"], "AST": values["ast_career"],
                    "FG_PCT": values["fg_pct"], "FG3_PCT": values["fg3_pct"],
                    "FT_PCT": values["ft_pct"], "FGM": row["fgm"], "FGA": row["fga"],
                    "FG3M": row["fg3m"], "FG3A": row["fg3a"], "FTM": row["ftm"],
                    "FTA": row["fta"], "MIN": row["minutes"], "PLAYER_ID": player.id,
                }
                payload = {
                    "source": "https://www.kaggle.com/datasets/sumitrodatta/nba-aba-baa-stats",
                    "source_version": 56, "source_file_sha256": SOURCE_SHA256,
                    "source_player_id": row["source_player_id"],
                    "source_seasons": row["source_seasons"],
                    "season_type": "Regular Season", "league": "NBA",
                    "resultSets": [{"name": "CareerTotalsRegularSeason",
                                    "headers": list(source_row), "rowSet": [list(source_row.values())]}],
                }
                old = tuple(getattr(player, field) for field in FIELDS)
                new = tuple(values[field] for field in FIELDS)
                if old == new and player.career_payload == payload:
                    unchanged += 1
                    continue
                mappings.append({"id": player.id, **values, "career_payload": payload})
            if mappings:
                await session.execute(update(Player), mappings)
                updated += len(mappings)

    try:
        await writer.submit(operation, wait=True)
        return updated, unchanged
    finally:
        await writer.stop()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--backup-directory", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    database = args.database.resolve(strict=True)
    candidates = validate_audit()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        for row in candidates:
            identity = connection.execute(
                "SELECT full_name,is_active FROM players WHERE id=?", (row["player_id"],)
            ).fetchone()
            if identity != (row["name"], 0):
                raise ValueError(f"Database identity/status mismatch for player {row['player_id']}")
    result = {"planned": len(candidates), "source_sha256": SOURCE_SHA256}
    if args.apply:
        result["backup"] = str(backup_sqlite(database, args.backup_directory))
        result["updated"], result["unchanged"] = asyncio.run(apply_candidates(database, candidates))
    else:
        result["status"] = "dry_run"
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
