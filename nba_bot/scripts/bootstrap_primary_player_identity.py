"""Materialize player identities in the primary DB from approved sources only.

The NBA static registry supplies identity and current-active status. Historical
biographical fields are enriched only through the archive's unique ID crosswalk.
No application or legacy database is read.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from importlib.metadata import version
from pathlib import Path

from nba_api.stats.static import players as nba_players

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bot.database.session import get_database_file_path


SOURCE_ID = "nba_api_static_players"


def _canonical_asset(players: list[dict]) -> bytes:
    safe = [{
        "id": int(row["id"]),
        "full_name": str(row["full_name"]),
        "first_name": str(row.get("first_name") or ""),
        "last_name": str(row.get("last_name") or ""),
        "is_active": bool(row.get("is_active", False)),
    } for row in sorted(players, key=lambda item: int(item["id"]))]
    return json.dumps(safe, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _height(inches: int | None) -> str | None:
    if inches is None:
        return None
    feet, remainder = divmod(inches, 12)
    return f"{feet}'{remainder}\""


def bootstrap(database_path: Path | None = None) -> dict[str, int | str]:
    path = database_path or get_database_file_path()
    if path is None or not path.is_file() or path.name != "nba_bot_primary.sqlite":
        raise RuntimeError("Refusing to populate a database other than nba_bot_primary.sqlite")

    registry = nba_players.get_players()
    payload = _canonical_asset(registry)
    source_hash = hashlib.sha256(payload).hexdigest()
    player_rows = {int(row["id"]): row for row in registry}
    package_version = version("nba_api")

    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA busy_timeout=10000")
        connection.execute("BEGIN IMMEDIATE")
        existing_players = connection.execute("SELECT count(*) FROM players").fetchone()[0]
        existing_source = connection.execute(
            "SELECT source_version FROM source_catalog WHERE source_id=?", (SOURCE_ID,)
        ).fetchone()
        if existing_players and not existing_source:
            raise RuntimeError("Primary players table contains untracked rows; refusing to overwrite")

        connection.execute(
            "INSERT INTO source_catalog(source_id,source_name,source_version,source_family,"
            "origin_url,independent_of_nba_stats,scope_notes) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(source_id) DO UPDATE SET source_name=excluded.source_name,"
            "source_version=excluded.source_version,source_family=excluded.source_family,"
            "origin_url=excluded.origin_url,independent_of_nba_stats=excluded.independent_of_nba_stats,"
            "scope_notes=excluded.scope_notes",
            (SOURCE_ID, "nba_api static player identity registry", package_version,
             "NBA Stats API-derived", "https://stats.nba.com/", 0,
             "Player ID, name and active flag only; historical statistics remain sourced from archive tables."),
        )
        connection.execute(
            "INSERT INTO source_assets(source_id,artifact_path,sha256,byte_size,asset_kind) "
            "VALUES(?,?,?,?,?) ON CONFLICT(artifact_path) DO UPDATE SET "
            "sha256=excluded.sha256,byte_size=excluded.byte_size,asset_kind=excluded.asset_kind",
            (SOURCE_ID, "nba_api.stats.static.players canonical identity export", source_hash,
             len(payload), "canonicalized API identity snapshot"),
        )

        enrichments = connection.execute(
            "SELECT CAST(x.nba_person_id AS INTEGER), p.position,p.height_inches,p.weight_pounds,p.college "
            "FROM archive_player_id_crosswalk x JOIN candidate_player p USING(bref_player_id) "
            "WHERE x.mapping_status='unique_name_candidate' AND x.nba_person_id IS NOT NULL "
            "AND lower(trim(x.full_name))=lower(trim(p.full_name))"
        ).fetchall()
        enriched = {row[0]: row[1:] for row in enrichments}

        records = []
        for player_id, player in player_rows.items():
            position = height = weight = college = None
            if player_id in enriched:
                position, height_inches, weight_pounds, college = enriched[player_id]
                height = _height(height_inches)
                weight = f"{weight_pounds} lb" if weight_pounds is not None else None
            records.append((
                player_id, player["full_name"], player.get("first_name") or "",
                player.get("last_name") or "", int(bool(player.get("is_active", False))),
                position, height, weight, college,
            ))

        connection.executemany(
            "INSERT INTO players(id,full_name,first_name,last_name,is_active,position,height,weight,college) "
            "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "full_name=excluded.full_name,first_name=excluded.first_name,last_name=excluded.last_name,"
            "is_active=excluded.is_active,position=COALESCE(excluded.position,players.position),"
            "height=COALESCE(excluded.height,players.height),weight=COALESCE(excluded.weight,players.weight),"
            "college=COALESCE(excluded.college,players.college)",
            records,
        )
        teams = connection.execute(
            "SELECT team_id,team_name,team_tricode FROM ("
            "SELECT team_id,team_name,team_tricode,row_number() OVER ("
            "PARTITION BY team_id ORDER BY last_seen_season DESC,team_name) AS row_num "
            "FROM archive_team_identity WHERE team_tricode IS NOT NULL AND trim(team_tricode)<>''"
            ") WHERE row_num=1 ORDER BY team_id"
        ).fetchall()
        connection.executemany(
            "INSERT INTO teams(id,full_name,abbreviation,conference,division) "
            "VALUES(?,?,?,'','') ON CONFLICT(id) DO UPDATE SET "
            "full_name=excluded.full_name,abbreviation=excluded.abbreviation",
            teams,
        )
        connection.commit()
        return {
            "database": str(path), "players": len(records),
            "teams": len(teams),
            "archive_identity_enrichments": len(enriched),
            "source_version": package_version, "source_sha256": source_hash,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    print(json.dumps(bootstrap(), ensure_ascii=False, indent=2))
