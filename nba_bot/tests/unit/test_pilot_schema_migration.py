import sqlite3
from bot.database.schema_migrations import migrate_unknown_values


def test_nullable_migration_preserves_records_indexes_and_is_idempotent():
    db=sqlite3.connect(':memory:')
    db.execute('CREATE TABLE players(id INTEGER PRIMARY KEY, full_name TEXT, is_active BOOLEAN NOT NULL)')
    db.execute('CREATE INDEX player_name ON players(full_name)')
    db.execute("INSERT INTO players VALUES(1,'Known',1)")
    migrate_unknown_values(db.execute)
    migrate_unknown_values(db.execute)
    db.execute("INSERT INTO players VALUES(2,'Unknown',NULL)")
    assert db.execute('SELECT * FROM players ORDER BY id').fetchall()==[(1,'Known',1),(2,'Unknown',None)]
    assert db.execute("SELECT name FROM sqlite_master WHERE name='player_name'").fetchone()
    assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
