import sqlite3
from contextlib import closing

import pytest

from bot.database import archive_read_repository, primary_history


@pytest.fixture
def team_catalogue(tmp_path, monkeypatch):
    path = tmp_path / "teams.sqlite"
    with closing(sqlite3.connect(path)) as db:
        for table in ("archive_team_identity", "archive_team_season_identity"):
            db.execute(f"CREATE TABLE {table}(team_id INTEGER,team_name TEXT,team_tricode TEXT)")
        db.execute("CREATE TABLE teams(id INTEGER,full_name TEXT,abbreviation TEXT)")
        db.executemany("INSERT INTO archive_team_identity VALUES(?,?,?)", [
            (1, "Los Angeles Lakers", "LAL"), (2, "Warriors", "GSW"),
            (3, "Straße", "GER"), (4, "Knicks", "KEL"),
            (5, "Équipe", "FRA"), (6, "İstanbul", "TUR"),
            (7, None, "UNK"), (8, " Boston", None),
        ])
        db.executemany("INSERT INTO archive_team_season_identity VALUES(?,?,?)", [
            (1, "Los Angeles Lakers", "LAL"), (9, "Knicks", "NYK"),
            (10, "Another Warriors", "GSW"),
        ])
        db.execute("INSERT INTO teams VALUES(1,'Los Angeles Lakers','LAL')")
        db.executemany("INSERT INTO archive_team_season_identity VALUES(?,?,?)",
            [(100 + i, f"Unrelated team {i}", f"U{i}") for i in range(2000)])
        db.commit()

    def connect():
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db

    monkeypatch.setattr(archive_read_repository, "_connect", connect)
    return path


def original_lookup(path, name):
    clean = str(name or "").strip().casefold()
    if not clean:
        return None
    with closing(sqlite3.connect(path)) as db:
        records = db.execute("SELECT team_id,team_name,team_tricode FROM archive_team_identity").fetchall()
        records += db.execute("SELECT team_id,team_name,team_tricode FROM archive_team_season_identity").fetchall()
        records += db.execute("SELECT id,full_name,abbreviation FROM teams").fetchall()
    ids = {pid for pid, full_name, abbreviation in records
           if clean in (str(full_name).casefold(), str(abbreviation or "").casefold())}
    return next(iter(ids)) if len(ids) == 1 else None


@pytest.mark.parametrize("query", [
    "LAL", " lal ", "LOS ANGELES LAKERS", "GSW", "Warriors", "missing", "",
    None, "strasse", "STRASSE", "knicks", "KNICKS", "équipe", "ÉQUIPE",
    "i̇stanbul", "İSTANBUL", "NONE", "UNK", "Boston", " Boston", "U1500",
])
def test_filter_preserves_unicode_ambiguity_nulls_and_normalization(team_catalogue, query):
    assert primary_history.team_id_by_name(query) == original_lookup(team_catalogue, query)


def test_unrelated_catalogue_rows_are_not_materialized(team_catalogue, monkeypatch):
    original = archive_read_repository._connect
    returned = []

    def measured():
        connection = original()

        def row_factory(cursor, values):
            row = sqlite3.Row(cursor, values)
            returned.append(dict(row))
            return row

        connection.row_factory = row_factory
        return connection

    monkeypatch.setattr(archive_read_repository, "_connect", measured)
    assert primary_history.team_id_by_name("LAL") == 1
    assert len(returned) < 20
    assert not any(str(row["team_name"]).startswith("Unrelated") for row in returned)


def test_missing_archive_tables_keep_current_team_fallback(team_catalogue):
    with closing(sqlite3.connect(team_catalogue)) as db:
        db.execute("DROP TABLE archive_team_identity")
        db.execute("DROP TABLE archive_team_season_identity")
        db.commit()
    assert primary_history.team_id_by_name("LAL") == 1
    assert primary_history.team_id_by_name("GSW") is None


def test_missing_database_returns_no_identity(monkeypatch):
    monkeypatch.setattr(archive_read_repository, "_connect", lambda: None)
    assert primary_history.team_id_by_name("LAL") is None
