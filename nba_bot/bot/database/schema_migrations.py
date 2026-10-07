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
