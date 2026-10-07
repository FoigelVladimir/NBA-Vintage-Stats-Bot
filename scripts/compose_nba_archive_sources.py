"""Build an isolated, provenance-preserving SQLite source layer for NBA history.

This does not create or modify the bot's application database. It consolidates
the pinned Basketball-Reference-derived CSV archive, historical season rows,
NBA Stats-derived player boxscore Parquet, and the official 2026 draft page.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "nba_bot" / "data" / "staging"
sys.path.insert(0, str(STAGING / ".audit_pydeps"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def ident(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def quote(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "p", "h3", "hr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "h3"}:
            self.parts.append("\n")


def read_official_2026_draft(path: Path) -> list[dict[str, object]]:
    raw = path.read_text(encoding="utf-8")
    match = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', raw
    )
    if not match:
        raise ValueError("NBA.com page has no __NEXT_DATA__ JSON")
    page = json.loads(match.group(1))
    bodies: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str) and "2026 Round 1 Draft Results" in node and "Malique Lewis" in node:
            bodies.append(node)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(page)
    if not bodies:
        raise ValueError("official 2026 draft article body is missing")
    # The embedded page contains both the rendered article HTML and a shorter
    # generated text copy. Prefer the HTML body so trade annotations survive.
    body = max(bodies, key=len)
    parser = TextExtractor()
    parser.feed(body)
    text = "".join(parser.parts)
    picks: list[dict[str, object]] = []
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line.replace("\xa0", " ")).strip()
        found = re.match(r"(\d{1,2})\.\s+(.+?)\s*$", line)
        if not found:
            continue
        overall = int(found.group(1))
        if not 1 <= overall <= 60:
            continue
        selection = found.group(2)
        affiliation = None
        if "(" in selection:
            selection, affiliation = selection.split("(", 1)
            affiliation = affiliation.split(")", 1)[0].strip()
        team = player = None
        for separator in (" draft ", " from "):
            if separator in selection:
                team, player = selection.split(separator, 1)
                break
        if not team or not player:
            raise ValueError(f"cannot parse official pick {overall}: {line!r}")
        picks.append({
            "overall_pick": overall,
            "round_number": 1 if overall <= 30 else 2,
            "round_pick": (overall - 1) % 30 + 1,
            "drafting_team": team.strip(),
            "player_name": player.strip(),
            "affiliation": affiliation,
            "raw_line": line.strip(),
        })
    if [pick["overall_pick"] for pick in picks] != list(range(1, 61)):
        raise ValueError(f"expected picks 1–60 in order, found {len(picks)}")
    return picks


def sqlite_type(arrow_type: object) -> str:
    name = str(arrow_type)
    if name.startswith(("int", "uint", "bool")):
        return "integer"
    if name.startswith(("float", "double")):
        return "real"
    return "text"


def build(output: Path) -> dict[str, object]:
    import pyarrow.parquet as parquet

    bref_dir = STAGING / "sumitrodatta-v56"
    eoin_appearances = STAGING / "eoinamoore-v515-season-appearances.jsonl"
    eoin_games = STAGING / "eoinamoore-v515-Games.csv"
    eoin_player_games = STAGING / "eoinamoore-v515-PlayerStatistics.csv"
    parquet_dir = STAGING / "sportsdataverse-nba-stats-player-boxscores"
    nba_db = STAGING / "nbadb-v238.sqlite"
    nba_2026_html = STAGING / "nba-com-2026-draft-order.html"
    inputs = [eoin_appearances, eoin_games, eoin_player_games, nba_db, nba_2026_html]
    inputs.extend(sorted(bref_dir.glob("*.csv")))
    inputs.extend(sorted(parquet_dir.glob("*.parquet")))
    missing = [str(path) for path in inputs if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing archive inputs: " + ", ".join(missing))
    hashes = {path: sha256(path) for path in inputs}
    nba_draft = read_official_2026_draft(nba_2026_html)

    if output.exists():
        raise FileExistsError(f"refusing to overwrite existing output: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(output)
    connection.execute("PRAGMA journal_mode=DELETE")
    connection.execute("PRAGMA synchronous=NORMAL")
    connection.executescript("""
        CREATE TABLE source_catalog (
            source_id TEXT PRIMARY KEY,
            source_name TEXT NOT NULL,
            source_version TEXT,
            source_family TEXT NOT NULL,
            origin_url TEXT,
            independent_of_nba_stats INTEGER NOT NULL,
            scope_notes TEXT NOT NULL
        );
        CREATE TABLE source_assets (
            source_id TEXT NOT NULL,
            artifact_path TEXT PRIMARY KEY,
            sha256 TEXT NOT NULL,
            byte_size INTEGER NOT NULL,
            asset_kind TEXT NOT NULL
        );
        CREATE TABLE source_tables (
            source_id TEXT NOT NULL,
            table_name TEXT NOT NULL,
            row_count INTEGER NOT NULL,
            min_year INTEGER,
            max_year INTEGER,
            field_counts_json TEXT NOT NULL,
            PRIMARY KEY(source_id, table_name)
        );
        CREATE TABLE source_exclusions (
            source_id TEXT NOT NULL,
            table_name TEXT NOT NULL,
            season_label TEXT NOT NULL,
            excluded_row_count INTEGER NOT NULL,
            reason TEXT NOT NULL,
            source_sha256 TEXT NOT NULL,
            PRIMARY KEY(source_id, table_name, season_label)
        );
    """)
    catalogs = [
        ("bref_v56", "Basketball-Reference historical CSV archive", "56", "Basketball-Reference-derived", "https://www.kaggle.com/datasets/sumitrodatta/nba-aba-baa-stats", 1, "Filter league explicitly; includes NBA, BAA and ABA depending on table. Draft CSV ends in 2025."),
        ("eoin_v515", "Historical NBA player game archive", "515", "NBA Stats-derived community archive", "https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores", 0, "Historical regular-season/playoff/game rows are imported; historical preseason rows are excluded from the database."),
        ("sportsdataverse_nba", "SportsDataverse NBA Stats player boxscores", "nba_stats_player_boxscores", "NBA Stats official-derived", "https://github.com/sportsdataverse/sportsdataverse-data", 0, "Pinned yearly Parquet releases; starts 1996–97."),
        ("nbadb_v238", "Open NBA DB snapshot", "238", "NBA Stats API-derived", "https://github.com/wyattowalsh/basketball", 0, "Use for crosswalk and comparison, not as an independent publisher."),
        ("nba_2026_draft", "NBA.com official 2026 draft results", "2026", "NBA.com official", "https://www.nba.com/news/2026-nba-draft-order", 0, "Official results page; parsed 60 selections; preserve raw lines."),
    ]
    connection.executemany("INSERT INTO source_catalog VALUES(?,?,?,?,?,?,?)", catalogs)
    for path in inputs:
        if path.is_relative_to(bref_dir):
            source_id, kind = "bref_v56", "raw_csv"
        elif path.suffix == ".parquet":
            source_id, kind = "sportsdataverse_nba", "raw_parquet"
        elif path == nba_db:
            source_id, kind = "nbadb_v238", "sqlite_reference"
        elif path == nba_2026_html:
            source_id, kind = "nba_2026_draft", "official_html"
        else:
            source_id, kind = "eoin_v515", "raw_csv_or_jsonl"
        connection.execute(
            "INSERT INTO source_assets VALUES(?,?,?,?,?)",
            (source_id, str(path.relative_to(ROOT)), hashes[path], path.stat().st_size, kind),
        )

    # Preserve complete rows and raw source values from every B-Ref-derived CSV.
    table_counts: list[dict[str, object]] = []
    for file in sorted(bref_dir.glob("*.csv")):
        table_name = "bref_" + ident(file.stem)
        with file.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = reader.fieldnames or []
            columns = [ident(header) for header in headers]
            if len(columns) != len(set(columns)):
                raise ValueError(f"duplicate normalized fields in {file.name}")
            connection.execute(
                f"CREATE TABLE {quote(table_name)} (source_row INTEGER PRIMARY KEY, "
                + ",".join(quote(column) + " TEXT" for column in columns)
                + ", source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL)"
            )
            placeholders = ",".join("?" for _ in range(len(columns) + 3))
            batch: list[tuple[object, ...]] = []
            years: list[int] = []
            league_counts: Counter[str] = Counter()
            count = 0
            for record in reader:
                count += 1
                if record.get("season", "").isdigit():
                    years.append(int(record["season"]))
                if record.get("lg"):
                    league_counts[record["lg"]] += 1
                batch.append((count, *[record.get(header) for header in headers], file.name, hashes[file]))
                if len(batch) >= 2000:
                    connection.executemany(f"INSERT INTO {quote(table_name)} VALUES({placeholders})", batch)
                    batch.clear()
            if batch:
                connection.executemany(f"INSERT INTO {quote(table_name)} VALUES({placeholders})", batch)
        table_counts.append({"source_id": "bref_v56", "table": table_name, "rows": count,
                             "min_year": min(years) if years else None,
                             "max_year": max(years) if years else None,
                             "field_counts": dict(league_counts)})

    # Load one normalized season-level source snapshot while referencing, rather
    # than duplicating, the large original game-level CSV and its game catalog.
    eoin_rows = []
    eoin_excluded: Counter[str] = Counter()
    with eoin_appearances.open(encoding="utf-8") as stream:
        for source_row, line in enumerate(stream, 1):
            if line.strip():
                row = json.loads(line)
                if re.sub(r"[^a-z]", "", str(row.get("season_type", "")).lower()) == "preseason":
                    eoin_excluded[str(row.get("season", "unknown"))] += 1
                    continue
                eoin_rows.append((source_row, row))
    eoin_fields = list(eoin_rows[0][1])
    connection.execute(
        "CREATE TABLE eoin_season_appearances (source_row INTEGER PRIMARY KEY, "
        + ",".join(quote(field) + " TEXT" for field in eoin_fields)
        + ", source_sha256 TEXT NOT NULL)"
    )
    placeholders = ",".join("?" for _ in range(len(eoin_fields) + 2))
    eoin_hash = hashes[eoin_appearances]
    connection.executemany(
        f"INSERT INTO eoin_season_appearances VALUES({placeholders})",
        [(source_row, *[str(row.get(field)) if row.get(field) is not None else None for field in eoin_fields], eoin_hash)
         for source_row, row in eoin_rows],
    )
    eoin_types = Counter(row["season_type"] for _, row in eoin_rows)
    table_counts.append({"source_id": "eoin_v515", "table": "eoin_season_appearances",
                         "rows": len(eoin_rows), "min_year": 1946, "max_year": 2025,
                         "field_counts": dict(eoin_types)})
    connection.executemany(
        "INSERT INTO source_exclusions VALUES(?,?,?,?,?,?)",
        [("eoin_v515", "eoin_season_appearances", season, count,
          "historical preseason statistics are out of scope", eoin_hash)
         for season, count in sorted(eoin_excluded.items())],
    )

    # Keep the complete official-derived seasonal boxscore rows, in year batches.
    parquet_files = sorted((STAGING / "sportsdataverse-nba-stats-player-boxscores").glob("*.parquet"))
    first = parquet.ParquetFile(parquet_files[0])
    arrow_fields = first.schema_arrow
    normalized_fields = [ident(field.name) for field in arrow_fields]
    connection.execute(
        "CREATE TABLE nba_stats_player_boxscores (source_row INTEGER PRIMARY KEY, "
        + ",".join(quote(ident(field.name)) + " " + sqlite_type(field.type) for field in arrow_fields)
        + ", source_file TEXT NOT NULL, source_sha256 TEXT NOT NULL)"
    )
    placeholders = ",".join("?" for _ in range(len(normalized_fields) + 3))
    source_row = 0
    stats_counts: Counter[str] = Counter()
    years: list[int] = []
    for file in parquet_files:
        pf = parquet.ParquetFile(file)
        file_hash = hashes[file]
        file_rows = 0
        for group_index in range(pf.num_row_groups):
            table = pf.read_row_group(group_index)
            batch: list[tuple[object, ...]] = []
            for record in table.to_pylist():
                source_row += 1
                file_rows += 1
                season = str(record.get("season", ""))
                year = int(season[:4]) if season[:4].isdigit() else None
                if year is not None:
                    years.append(year)
                stats_counts[str(record.get("season_type_id", "unknown"))] += 1
                batch.append((source_row, *[record.get(field.name) for field in arrow_fields], file.name, file_hash))
                if len(batch) >= 3000:
                    connection.executemany(f"INSERT INTO nba_stats_player_boxscores VALUES({placeholders})", batch)
                    batch.clear()
            if batch:
                connection.executemany(f"INSERT INTO nba_stats_player_boxscores VALUES({placeholders})", batch)
        table_counts.append({"source_id": "sportsdataverse_nba", "table": file.stem,
                             "rows": file_rows, "min_year": int(file.stem.rsplit("_", 1)[1]) - 1,
                             "max_year": int(file.stem.rsplit("_", 1)[1]), "field_counts": {}})
    table_counts.append({"source_id": "sportsdataverse_nba", "table": "nba_stats_player_boxscores",
                         "rows": source_row, "min_year": min(years), "max_year": max(years),
                         "field_counts": dict(stats_counts)})

    # Official draft 2026 supplements the B-Ref file, whose last draft class is 2025.
    connection.execute("""
        CREATE TABLE nba_2026_draft_picks (
            overall_pick INTEGER PRIMARY KEY, round_number INTEGER NOT NULL,
            round_pick INTEGER NOT NULL, drafting_team TEXT NOT NULL,
            player_name TEXT NOT NULL, affiliation TEXT, raw_line TEXT NOT NULL,
            source_url TEXT NOT NULL, source_sha256 TEXT NOT NULL
        )
    """)
    page_hash = hashes[nba_2026_html]
    connection.executemany(
        "INSERT INTO nba_2026_draft_picks VALUES(?,?,?,?,?,?,?,?,?)",
        [(pick["overall_pick"], pick["round_number"], pick["round_pick"],
          pick["drafting_team"], pick["player_name"], pick["affiliation"], pick["raw_line"],
          "https://www.nba.com/news/2026-nba-draft-order", page_hash) for pick in nba_draft],
    )
    table_counts.append({"source_id": "nba_2026_draft", "table": "nba_2026_draft_picks",
                         "rows": 60, "min_year": 2026, "max_year": 2026, "field_counts": {}})

    for item in table_counts:
        connection.execute(
            "INSERT INTO source_tables VALUES(?,?,?,?,?,?)",
            (item["source_id"], item["table"], item["rows"], item["min_year"], item["max_year"],
             json.dumps(item["field_counts"], ensure_ascii=False, sort_keys=True)),
        )
    connection.execute("CREATE INDEX ix_eoin_season_key ON eoin_season_appearances(season, season_type, team_id, player_id)")
    connection.execute("CREATE INDEX ix_nba_stats_season_player ON nba_stats_player_boxscores(season, person_id)")
    connection.commit()
    integrity = connection.execute("PRAGMA quick_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"SQLite quick_check failed: {integrity}")
    connection.close()
    assets_db = sqlite3.connect(output)
    source_assets = assets_db.execute(
        "SELECT * FROM source_assets ORDER BY source_id, artifact_path"
    ).fetchall()
    assets_db.close()
    manifest = {
        "build_status": "source_layer_only_not_application_database",
        "build_script": "scripts/compose_nba_archive_sources.py",
        "database": str(output.relative_to(ROOT)),
        "database_sha256": sha256(output),
        "sqlite_quick_check": integrity,
        "sources": [
            {"source_id": row[0], "source_name": row[1], "source_version": row[2],
             "source_family": row[3], "origin_url": row[4],
             "independent_of_nba_stats": bool(row[5]), "scope_notes": row[6]}
            for row in catalogs
        ],
        "source_assets": [
            {"source_id": row[0], "artifact_path": row[1], "sha256": row[2],
             "byte_size": row[3], "asset_kind": row[4]}
            for row in source_assets
        ],
        "source_tables": table_counts,
        "excluded_source_rows": {
            "source_id": "eoin_v515", "table": "eoin_season_appearances",
            "reason": "historical preseason statistics are out of scope",
            "rows": sum(eoin_excluded.values()), "by_season": dict(sorted(eoin_excluded.items())),
        },
        "limitations": [
            "Raw archive ingestion does not imply every field is historically applicable or verified.",
            "NBA Stats, SportsDataverse and Eoin archives overlap in upstream source family.",
            "B-Ref CSV leagues must be filtered by NBA/BAA/ABA according to product scope.",
            "2026 picks are official NBA.com article records; the B-Ref CSV draft archive ends in 2025.",
        ],
    }
    manifest_path = output.with_suffix(".json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"database": str(output), "database_sha256": manifest["database_sha256"],
            "bytes": output.stat().st_size, "quick_check": integrity,
            "bref_tables": sum(1 for item in table_counts if item["source_id"] == "bref_v56"),
            "bref_rows": sum(int(item["rows"]) for item in table_counts if item["source_id"] == "bref_v56"),
            "eoin_season_rows": len(eoin_rows), "nba_stats_boxscore_rows": source_row,
            "nba_2026_draft_rows": len(nba_draft), "manifest": str(manifest_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=STAGING / "nba-archive-composition-v2.sqlite")
    args = parser.parse_args()
    result = build(args.output.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
