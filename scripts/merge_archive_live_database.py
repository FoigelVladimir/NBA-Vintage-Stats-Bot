"""Build an offline candidate from an archive database and local live state.

Inputs are never modified. Both must be stopped; conflicting user preferences or
unreviewed runtime schemas fail rather than silently losing data.
"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3


LIVE_TABLES = ('live_player_games', 'live_player_seasons',
               'current_team_metadata_evidence')
OPTIONAL_LIVE_TABLES = ('player_game_log_records',)


def readonly(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


def digest_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def tables(db):
    return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def insert(db, table, row):
    columns = ','.join('"' + name + '"' for name in row)
    db.execute(f'INSERT INTO "{table}" ({columns}) VALUES ({",".join("?" for _ in row)})',
               tuple(row.values()))


def validate(db):
    if [r[0] for r in db.execute('PRAGMA quick_check')] != ['ok']:
        raise ValueError('SQLite integrity check failed')
    if db.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Foreign key integrity check failed')


def merge(archive, live, output):
    paths = [Path(p).resolve() for p in (archive, live, output)]
    archive, live, output = paths
    if len(set(paths)) != 3 or output.exists():
        raise ValueError('Require distinct inputs and a new output path')
    output.parent.mkdir(parents=True, exist_ok=True)
    with closing(readonly(archive)) as source, closing(readonly(live)) as local:
        # The complete candidate is checked below. Repeating full scans of both
        # multi-gigabyte inputs adds no protection beyond the final validation;
        # inputs remain read-only even when copying or reconciliation fails.
        for db in (source, local):
            if db.execute("SELECT 1 FROM sync_jobs WHERE state='running' OR lease_owner IS NOT NULL OR lease_until IS NOT NULL LIMIT 1").fetchone():
                raise ValueError('Active leases: stop both workers before merging')
        if 'source_issues' in tables(local) and local.execute('SELECT 1 FROM source_issues LIMIT 1').fetchone():
            raise ValueError('Local quarantine requires explicit reconciliation')
        preferences = lambda db: [tuple(r) for r in db.execute('SELECT * FROM user_preferences ORDER BY rowid')]
        if preferences(source) != preferences(local):
            raise ValueError('User preferences differ; explicit reconciliation required')
        for table in ('data_snapshots', 'sync_jobs', 'user_preferences'):
            if [tuple(r) for r in source.execute(f'PRAGMA table_info("{table}")')] != [tuple(r) for r in local.execute(f'PRAGMA table_info("{table}")')]:
                raise ValueError(f'Runtime schema differs: {table}')
        live_tables = LIVE_TABLES + tuple(name for name in OPTIONAL_LIVE_TABLES if name in tables(local))
        if set(live_tables) & tables(source):
            raise ValueError('Archive already contains live tables; review their contents first')
        with closing(sqlite3.connect(output)) as target:
            target.row_factory = sqlite3.Row
            source.backup(target)
            target.execute('PRAGMA foreign_keys=ON')
            with target:
                offset = target.execute('SELECT COALESCE(MAX(id),0) FROM data_snapshots').fetchone()[0]
                for table in live_tables:
                    definition = local.execute('SELECT sql FROM sqlite_master WHERE type="table" AND name=?', (table,)).fetchone()
                    if not definition:
                        raise ValueError(f'Local live table missing: {table}')
                    target.execute(definition[0])
                    for row in local.execute('SELECT sql FROM sqlite_master WHERE type="index" AND tbl_name=? AND sql IS NOT NULL', (table,)):
                        target.execute(row[0])
                originals = {row['id']: dict(row) for row in local.execute('SELECT * FROM data_snapshots')}
                rebuilt = {}

                def rebuild(snapshot_id, visiting=frozenset()):
                    if snapshot_id in rebuilt:
                        return rebuilt[snapshot_id]
                    if snapshot_id in visiting:
                        raise ValueError('Cyclic snapshot evidence')
                    row = dict(originals[snapshot_id])

                    def rewrite(value):
                        if isinstance(value, list):
                            return [rewrite(item) for item in value]
                        if not isinstance(value, dict):
                            return value
                        result = {key: rewrite(item) for key, item in value.items()}
                        reference = value.get('snapshot_id')
                        if isinstance(reference, int):
                            result['snapshot_id'] = reference + offset
                            if 'sha256' in value and reference in originals:
                                result['sha256'] = rebuild(reference, visiting | {snapshot_id})['content_sha256']
                        return result

                    row['id'] += offset
                    row['payload'] = json.dumps(rewrite(json.loads(row['payload'])), sort_keys=True,
                                                separators=(',', ':'), ensure_ascii=False, allow_nan=False)
                    row['content_sha256'] = hashlib.sha256(row['payload'].encode('utf-8')).hexdigest()
                    rebuilt[snapshot_id] = row
                    return row

                for snapshot_id in sorted(originals):
                    row = rebuild(snapshot_id)
                    insert(target, 'data_snapshots', row)
                for table in live_tables:
                    for raw in local.execute(f'SELECT * FROM "{table}"'):
                        row = dict(raw)
                        if table in ('live_player_games', 'player_game_log_records'):
                            row['snapshot_id'] += offset
                        insert(target, table, row)
                # Retain newer execution history, but never shorten either cooldown.
                for raw in local.execute('SELECT * FROM sync_jobs'):
                    local_row = dict(raw)
                    other = target.execute('SELECT * FROM sync_jobs WHERE data_key=?', (local_row['data_key'],)).fetchone()
                    if other is None:
                        local_row.pop('id')
                        insert(target, 'sync_jobs', local_row)
                        continue
                    row = local_row if local_row['updated_at'] > other['updated_at'] else dict(other)
                    row['next_attempt_at'] = max(local_row['next_attempt_at'], other['next_attempt_at'])
                    row['id'] = other['id']
                    if row['state'] == 'running':
                        raise ValueError('Running job cannot be imported')
                    target.execute('DELETE FROM sync_jobs WHERE id=?', (other['id'],))
                    insert(target, 'sync_jobs', row)
                if 'pilot_usage_daily' in tables(local) and 'pilot_usage_daily' in tables(source):
                    for row in local.execute('SELECT * FROM pilot_usage_daily'):
                        target.execute('''INSERT INTO pilot_usage_daily(day,section,outcome,count)
                            VALUES(?,?,?,?) ON CONFLICT(day,section,outcome) DO UPDATE
                            SET count=MAX(pilot_usage_daily.count,excluded.count)''', tuple(row))
                # Fill only unknown fields; evidence must match each retained value.
                for row in target.execute('SELECT * FROM current_team_metadata_evidence').fetchall():
                    field = row['field']
                    if field not in ('conference', 'division'):
                        raise ValueError('Unexpected team evidence field')
                    team = target.execute(f'SELECT "{field}" FROM teams WHERE id=?', (row['team_id'],)).fetchone()
                    if not team:
                        raise ValueError('Team evidence references missing identity')
                    if team[0] not in (None, '', row['value']):
                        raise ValueError('Conflicting team metadata; explicit reconciliation required')
                    target.execute(f'UPDATE teams SET "{field}"=? WHERE id=?', (row['value'],row['team_id']))
                validate(target)
            counts = {name: target.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                      for name in ('data_snapshots', 'sync_jobs', *LIVE_TABLES)}
    return {'snapshot_id_offset': offset, 'counts': counts,
            'archive_sha256': digest_file(archive), 'live_sha256': digest_file(live),
            'output_sha256': digest_file(output)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive', 'live', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(merge(args.archive, args.live, args.output)))
