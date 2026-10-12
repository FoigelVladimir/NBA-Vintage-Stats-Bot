"""Idempotent SQLite nullability migrations, preserving rows, indexes and triggers."""
import re

NULLABLE_COLUMNS = {
    'players': {'is_active'},
    'team_ratings': {'pace','ortg','drtg','net_rating','pts_per_game','opp_pts_per_game'},
    'historical_draft_picks': {'overall_pick','round_num'},
    'historical_all_star_rosters': {'is_starter'},
}


def migrate_unknown_values(execute):
    for table, requested in NULLABLE_COLUMNS.items():
        info = list(execute(f'PRAGMA table_info("{table}")'))
        changes = {r[1] for r in info if r[1] in requested and r[3]}
        if not changes:
            continue
        # These application tables have no incoming references today. Fail if that changes.
        for name, in execute("SELECT name FROM sqlite_master WHERE type='table'"):
            if any(r[2] == table for r in execute(f'PRAGMA foreign_key_list("{name}")')):
                raise ValueError(f'Nullability migration needs explicit FK handling: {table}')
        sql = execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()[0]
        artifacts = [r[0] for r in execute("SELECT sql FROM sqlite_master WHERE tbl_name=? AND type IN ('index','trigger') AND sql IS NOT NULL",(table,))]
        replacement = '__nullable_'+table
        sql = re.sub(r'^CREATE TABLE\s+(?:"'+table+r'"|'+table+r')',f'CREATE TABLE "{replacement}"',sql,flags=re.I)
        for column in changes:
            sql = re.sub(r'((?:"'+column+r'"|\b'+column+r'\b)\s+\w+(?:\([^)]*\))?)\s+NOT NULL',r'\1',sql,flags=re.I)
        execute(sql)
        cols = ','.join('"'+r[1]+'"' for r in info)
        execute(f'INSERT INTO "{replacement}" ({cols}) SELECT {cols} FROM "{table}"')
        execute(f'DROP TABLE "{table}"')
        execute(f'ALTER TABLE "{replacement}" RENAME TO "{table}"')
        for statement in artifacts:
            execute(statement)


def migrate_legacy_columns(sync_conn):
    # Fail visibly if a migration cannot be applied; never report a broken schema as ready.
    migrations = {
        "players": [
            ("position", "TEXT"), ("jersey", "TEXT"), ("height", "TEXT"),
            ("weight", "TEXT"), ("draft_info", "TEXT"), ("college", "TEXT"),
            ("pts_career", "REAL"), ("reb_career", "REAL"), ("ast_career", "REAL"),
            ("gp_career", "INTEGER"), ("fg_pct", "REAL"), ("fg3_pct", "REAL"),
            ("ft_pct", "REAL"), ("career_payload", "JSON"),
        ],
        "historical_standings": [("points_pg", "REAL"), ("opp_points_pg", "REAL")],
    }
    for table, columns in migrations.items():
        existing = {
            row[1] for row in sync_conn.exec_driver_sql(f"PRAGMA table_info({table});")
        }
        for name, column_type in columns:
            if name not in existing:
                sync_conn.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN {name} {column_type};"
                )


def migrate_request_budget(sync_conn):
    columns = {row[1] for row in sync_conn.exec_driver_sql('PRAGMA table_info(sync_jobs)')}
    if 'network_attempts' not in columns:
        sync_conn.exec_driver_sql('ALTER TABLE sync_jobs ADD COLUMN network_attempts INTEGER NOT NULL DEFAULT 0')


def migrate_versioned(sync_conn):
    """Record ordered, transactional upgrades; backup restore is the rollback path."""
    sync_conn.exec_driver_sql("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
    versions = {row[0] for row in sync_conn.exec_driver_sql("SELECT version FROM schema_version")}
    if versions - {1, 2, 3}:
        raise ValueError("database schema is newer than this application")
    migrations = ((1, "legacy-additive-columns", migrate_legacy_columns),
                  (2, "nullable-unknown-values", lambda conn: migrate_unknown_values(conn.exec_driver_sql)),
                  (3, "durable-network-attempt-budget", migrate_request_budget))
    for version, name, migration in migrations:
        if version not in versions:
            migration(sync_conn)
            sync_conn.exec_driver_sql("INSERT INTO schema_version(version, name, applied_at) VALUES (?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))", (version, name))
    violation = sync_conn.exec_driver_sql("PRAGMA foreign_key_check").first()
    if violation is not None:
        raise ValueError("foreign key integrity check failed; restore backup, do not delete rows")
