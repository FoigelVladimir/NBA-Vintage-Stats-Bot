"""Publish a tested archive snapshot without replacing users or live snapshots.

Run only with polling stopped. Both databases must use identical source manifests.
The staged file is a consistent SQLite backup, not a legacy catalogue.
"""
import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


TABLES = tuple('''archive_player_id_crosswalk archive_team_identity
archive_team_season_identity historical_standings historical_playoffs_series
historical_honors_rosters historical_all_star_games historical_champion_rosters
historical_season_awards archive_all_star_selections archive_all_star_results
archive_catalogue_evidence archive_event_awards archive_award_conflicts
archive_official_finals archive_champion_evidence archive_official_finals_resolution
guide_import_evidence guide_import_issues historical_team_catalog archive_season_coaches
archive_team_groups archive_player_game_impact archive_player_impact
archive_player_career_usage archive_scoring_leaders archive_current_team_membership
guide_series_exclusions archive_impact_derivations archive_team_season_metadata
archive_all_star_metadata archive_all_star_mvp_selection archive_playoff_group_games
'''.split())


def fingerprint(db, table):
    digest = hashlib.sha256()
    for row in db.execute(f'SELECT * FROM "{table}" ORDER BY rowid'):
        digest.update(json.dumps(row, ensure_ascii=False, default=str).encode('utf-8'))
    return digest.hexdigest()


def apply(primary, staged, backup_dir):
    primary, staged = Path(primary).resolve(), Path(staged).resolve()
    if primary == staged or not primary.is_file() or not staged.is_file():
        raise ValueError('Two distinct existing SQLite databases are required')
    with sqlite3.connect(primary) as db:
        db.execute('ATTACH DATABASE ? AS staged', (str(staged),))
        for schema in ('main', 'staged'):
            if db.execute(f'PRAGMA {schema}.quick_check').fetchone()[0] != 'ok':
                raise ValueError(f'{schema} database integrity failed')
        for table in ('source_assets', 'source_catalog', 'candidate_meta'):
            for first, second in (('main','staged'), ('staged','main')):
                if db.execute(f'SELECT 1 FROM (SELECT * FROM {first}.{table} EXCEPT SELECT * FROM {second}.{table}) LIMIT 1').fetchone():
                    raise ValueError(f'Different source baseline: {table}')
        preserved = {table: fingerprint(db, table) for table in ('user_preferences','data_snapshots','sync_jobs','pilot_usage_daily','players','teams')}
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        backup = Path(backup_dir).resolve() / f'primary-before-release-{stamp}.sqlite'
        backup.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(backup) as destination:
            db.backup(destination)
            if destination.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise ValueError('Backup verification failed')
        db.execute('BEGIN IMMEDIATE')
        counts = {}
        for table in TABLES:
            source = db.execute('SELECT sql FROM staged.sqlite_master WHERE type="table" AND name=?', (table,)).fetchone()
            if not source:
                raise ValueError(f'Missing tested archive table: {table}')
            existing = db.execute('SELECT sql FROM main.sqlite_master WHERE type="table" AND name=?', (table,)).fetchone()
            if existing and existing[0] != source[0]:
                raise ValueError(f'Unreviewed schema change: {table}')
            if not existing:
                db.execute(source[0])
                for (index_sql,) in db.execute('SELECT sql FROM staged.sqlite_master WHERE type="index" AND tbl_name=? AND sql IS NOT NULL', (table,)).fetchall():
                    db.execute(index_sql)
            db.execute(f'DELETE FROM main."{table}"')
            db.execute(f'INSERT INTO main."{table}" SELECT * FROM staged."{table}"')
            counts[table] = db.execute(f'SELECT COUNT(*) FROM main."{table}"').fetchone()[0]
        for table, digest in preserved.items():
            if fingerprint(db, table) != digest:
                raise ValueError(f'Protected table changed: {table}')
        if db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('Foreign key integrity failed')
        db.commit()
        if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise ValueError('Published database integrity failed; restore verified backup')
    return dict(backup=str(backup), preserved_tables=list(preserved), counts=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('primary', 'staged', 'backup-dir'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    print(json.dumps(apply(args.primary, args.staged, args.backup_dir)))
