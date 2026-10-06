"""Import the source-checked Wilt career totals through the SQLite writer."""
from __future__ import annotations

import argparse
import asyncio
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nba_bot"))

from bot.database.models import Player  # noqa: E402
from bot.database.writer import AsyncDatabaseWriter  # noqa: E402

SOURCE = ROOT / "nba_bot/data/staging/wilt_chamberlain_career_regular_season.json"
FIELDS = ("GP", "MIN", "PTS", "REB", "AST", "FGM", "FGA", "FTM", "FTA", "FG3M", "FG3A", "STL", "BLK")


def prepare() -> tuple[dict, dict]:
    evidence = json.loads(SOURCE.read_text(encoding="utf-8"))
    if (evidence["player_id"], evidence["player_name"], evidence["season_type"]) != (
        76375, "Wilt Chamberlain", "Regular Season"
    ) or not evidence["source"].startswith("https://www.nba.com/stats/alltime-leaders"):
        raise ValueError("Unexpected source identity")
    totals = evidence["totals"]
    if set(totals) != set(FIELDS) or (totals["GP"], totals["PTS"], totals["FGM"], totals["FGA"],
                                      totals["FTM"], totals["FTA"]) != (1045, 31419, 12681, 23497, 6057, 11862):
        raise ValueError("Source totals differ from independently checked values")
    if totals["FGM"] > totals["FGA"] or totals["FTM"] > totals["FTA"]:
        raise ValueError("Impossible shooting totals")
    fg_pct = totals["FGM"] / totals["FGA"]
    ft_pct = totals["FTM"] / totals["FTA"]
    row = {**totals, "PLAYER_ID": evidence["player_id"], "FG_PCT": fg_pct,
           "FG3_PCT": None, "FT_PCT": ft_pct}
    payload = {
        "source_url": evidence["source"],
        "source_observed_at_utc": evidence["observed_at_utc"],
        "resultSets": [{"name": "CareerTotalsRegularSeason", "headers": list(row),
                        "rowSet": [list(row.values())]}],
    }
    return evidence, payload


def backup_sqlite(database: Path, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = (directory / f"{database.stem}-before-wilt-{stamp}.sqlite").resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(target)) as destination:
            source.backup(destination)
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as check:
        if check.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup failed SQLite integrity check")
    return target


async def apply(database: Path, payload: dict) -> str:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
    maker = async_sessionmaker(engine, expire_on_commit=False)
    writer = AsyncDatabaseWriter(maker)
    writer.start()
    status = "unchanged"

    async def operation(session):
        nonlocal status
        player = (await session.execute(select(Player).where(Player.id == 76375))).scalar_one_or_none()
        if player is None or player.full_name != "Wilt Chamberlain":
            raise ValueError("Working identity does not match verified source")
        row = dict(zip(payload["resultSets"][0]["headers"], payload["resultSets"][0]["rowSet"][0]))
        if player.career_payload == payload:
            return
        for field, value in (("gp_career", row["GP"]), ("pts_career", row["PTS"]),
                             ("reb_career", row["REB"]), ("ast_career", row["AST"])):
            old = getattr(player, field)
            if old is not None and float(old) != float(value):
                raise ValueError(f"Existing {field} conflicts with official source")
        player.gp_career = row["GP"]
        player.pts_career = row["PTS"]
        player.reb_career = row["REB"]
        player.ast_career = row["AST"]
        player.fg_pct = row["FG_PCT"]
        player.ft_pct = row["FT_PCT"]
        player.fg3_pct = None
        player.career_payload = payload
        status = "updated"

    try:
        await writer.submit(operation, wait=True)
        return status
    finally:
        await writer.stop()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--backup-directory", required=True, type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    database = args.database.resolve(strict=True)
    evidence, payload = prepare()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
        identity = source.execute("SELECT full_name,gp_career,pts_career FROM players WHERE id=?",
                                  (evidence["player_id"],)).fetchone()
    if identity is None or identity[0] != evidence["player_name"]:
        raise ValueError("Player missing or name differs")
    report = {"player_id": evidence["player_id"], "before": identity[1:], "source": evidence["source"]}
    if args.apply:
        report["backup"] = str(backup_sqlite(database, args.backup_directory))
        report["status"] = asyncio.run(apply(database, payload))
    else:
        report["status"] = "dry_run"
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
