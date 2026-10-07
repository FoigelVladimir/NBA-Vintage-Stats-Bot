"""Create a fresh bot database from the approved archive candidate only.

No tables or rows are copied from the existing application database. The archive
candidate remains available as the reproducible source layer; this script makes a
working prototype by copying it and adding the current application's empty schema.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "nba_bot"
SOURCE = APP_ROOT / "data" / "staging" / "nba-archive-app-candidate-v13.sqlite"
OUTPUT = APP_ROOT / "nba_bot_primary.sqlite"
MANIFEST = APP_ROOT / "data" / "staging" / "nba-primary-prototype-v1.json"


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def normalized_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def build_archive_id_crosswalk(connection: sqlite3.Connection) -> dict[str, int]:
    """Resolve archive player slugs to NBA person IDs only on unique exact-name evidence."""
    bref_by_name: dict[str, set[str]] = defaultdict(set)
    bref_rows: dict[str, tuple[str, str, str]] = {}
    for slug, name, source_file, source_hash in connection.execute(
        "SELECT bref_player_id,full_name,source_file,source_sha256 FROM candidate_player"
    ):
        key = normalized_name(name)
        if key:
            bref_by_name[key].add(slug)
            bref_rows[slug] = (name, source_file, source_hash)

    eoin_by_name: dict[str, set[str]] = defaultdict(set)
    eoin_rows: dict[tuple[str, str], tuple[int, str, str]] = {}
    for player_id, name, source_row, source_file, source_hash in connection.execute(
        "SELECT player_id,player_name,min(source_row),source_file,source_sha256 "
        "FROM candidate_game_player_observation WHERE source_id='eoin_v515' "
        "AND player_id IS NOT NULL GROUP BY player_id,player_name,source_file,source_sha256"
    ):
        key = normalized_name(name)
        person_id = str(player_id).strip()
        if key and person_id.isdigit():
            eoin_by_name[key].add(person_id)
            eoin_rows[(key, person_id)] = (int(source_row), source_file, source_hash)

    candidates: dict[str, set[str]] = defaultdict(set)
    candidate_evidence: dict[tuple[str, str], tuple[int, str, str]] = {}
    statuses: dict[str, str] = {}
    for key, bref_ids in bref_by_name.items():
        nba_ids = eoin_by_name.get(key, set())
        if not nba_ids:
            for bref_id in bref_ids:
                statuses[bref_id] = "no_eoin_name_match"
            continue
        if len(bref_ids) != 1 or len(nba_ids) != 1:
            for bref_id in bref_ids:
                statuses[bref_id] = "ambiguous_name"
            continue
        bref_id, nba_id = next(iter(bref_ids)), next(iter(nba_ids))
        candidates[bref_id].add(nba_id)
        candidate_evidence[(bref_id, nba_id)] = eoin_rows[(key, nba_id)]

    inverse: dict[str, set[str]] = defaultdict(set)
    for bref_id, nba_ids in candidates.items():
        for nba_id in nba_ids:
            inverse[nba_id].add(bref_id)

    connection.execute("""
      CREATE TABLE archive_player_id_crosswalk(
        bref_player_id TEXT PRIMARY KEY,
        nba_person_id INTEGER UNIQUE,
        full_name TEXT NOT NULL,
        normalized_name TEXT NOT NULL,
        mapping_status TEXT NOT NULL,
        mapping_method TEXT NOT NULL,
        bref_source_file TEXT NOT NULL,
        bref_source_sha256 TEXT NOT NULL,
        eoin_source_file TEXT,
        eoin_source_sha256 TEXT,
        eoin_source_row INTEGER
      )
    """)
    connection.execute("CREATE INDEX ix_archive_player_id_crosswalk_person "
                       "ON archive_player_id_crosswalk(nba_person_id)")
    connection.execute("CREATE INDEX IF NOT EXISTS ix_archive_season_player "
                       "ON candidate_player_season_stats(league,bref_player_id,season_end_year)")
    rows = []
    mapped = 0
    for bref_id, (name, bref_file, bref_hash) in bref_rows.items():
        nba_ids = candidates.get(bref_id, set())
        if len(nba_ids) == 1:
            nba_id = next(iter(nba_ids))
            if len(inverse[nba_id]) == 1:
                source_row, eoin_file, eoin_hash = candidate_evidence[(bref_id, nba_id)]
                status, person_id = "unique_name_candidate", int(nba_id)
                mapped += 1
            else:
                status, person_id = "ambiguous_name", None
                source_row = eoin_file = eoin_hash = None
        else:
            status = statuses.get(bref_id, "ambiguous_name" if nba_ids else "no_eoin_name_match")
            person_id = None
            source_row = eoin_file = eoin_hash = None
        rows.append((bref_id, person_id, name, normalized_name(name), status,
                     "unique exact normalized name across B-Ref player and Eoin game archives"
                     if person_id is not None else "unresolved; no ID synthesized",
                     bref_file, bref_hash, eoin_file, eoin_hash, source_row))
    connection.executemany("INSERT INTO archive_player_id_crosswalk VALUES(?,?,?,?,?,?,?,?,?,?,?)", rows)

    # Compact, indexed team identity dimension for draft display and future team archive adapters.
    connection.execute("""
      CREATE TABLE archive_team_identity(
        team_id INTEGER,
        team_name TEXT NOT NULL,
        team_tricode TEXT,
        last_seen_season INTEGER,
        source_id TEXT NOT NULL,
        source_file TEXT NOT NULL,
        source_sha256 TEXT NOT NULL,
        PRIMARY KEY(team_id,team_name,team_tricode)
      )
    """)
    connection.execute("""
      INSERT INTO archive_team_identity
      SELECT team_id,team_name,team_tricode,season,'sportsdataverse_nba',
             source_file,source_sha256
      FROM (
        SELECT team_id,team_name,team_tricode,season,source_file,source_sha256,
               row_number() OVER (
                 PARTITION BY team_id,team_name,team_tricode ORDER BY season DESC
               ) AS row_rank
        FROM nba_stats_player_boxscores
        WHERE team_id IS NOT NULL AND team_name IS NOT NULL AND team_tricode IS NOT NULL
      ) WHERE row_rank=1
    """)
    connection.execute("CREATE INDEX ix_archive_team_identity_name "
                       "ON archive_team_identity(team_name)")
    connection.execute("CREATE INDEX ix_archive_team_identity_tricode "
                       "ON archive_team_identity(team_tricode)")
    connection.commit()
    return {"archive_players": len(rows), "unique_nba_person_id_mappings": mapped,
            "unresolved_archive_players": len(rows) - mapped,
            "archived_team_identity_rows": connection.execute(
                "SELECT count(*) FROM archive_team_identity"
            ).fetchone()[0]}


def build() -> dict[str, object]:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    if OUTPUT.exists():
        raise FileExistsError(f"refusing to overwrite {OUTPUT}")
    sys.path.insert(0, str(APP_ROOT))
    from bot.database.models import Base  # noqa: PLC0415

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE, OUTPUT)
    engine = create_engine(f"sqlite:///{OUTPUT.as_posix()}")
    try:
        Base.metadata.create_all(engine)
    finally:
        engine.dispose()

    connection = sqlite3.connect(str(OUTPUT))
    try:
        crosswalk_counts = build_archive_id_crosswalk(connection)
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        all_tables = sorted(row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ))
        app_schema = sorted(
            table.name for table in Base.metadata.sorted_tables
        )
        if not set(app_schema).issubset(all_tables):
            raise RuntimeError("some application schema tables were not created")
        archive_tables = sorted(set(all_tables) - set(app_schema))
        manifest: dict[str, object] = {
            "purpose": "fresh bot database prototype; built from approved archive candidate only",
            "source_candidate": str(SOURCE.relative_to(ROOT)),
            "source_candidate_sha256": digest(SOURCE),
            "output": str(OUTPUT.relative_to(ROOT)),
            "output_sha256": digest(OUTPUT),
            "output_bytes": OUTPUT.stat().st_size,
            "sqlite_integrity_check": integrity,
            "application_schema_tables_added": app_schema,
            "archive_player_id_crosswalk": crosswalk_counts,
            "archive_tables_retained": len(archive_tables),
            "archive_tables": archive_tables,
            "total_tables": len(all_tables),
            "old_application_database_rows_copied": 0,
            "legacy_database_rows_copied": 0,
            "preseason_observations_in_archive": 0,
        }
    finally:
        connection.close()

    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
