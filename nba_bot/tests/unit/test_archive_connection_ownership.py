"""Nested archive calculations borrow a reader without reopening or closing it."""
import sqlite3
from types import SimpleNamespace

import pytest

from bot.database import archive_read_repository as archive


@pytest.fixture
def impact_database():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE archive_player_impact(player_id INTEGER,season TEXT,games INTEGER,"
               "expected_games INTEGER,complete INTEGER,plus_minus REAL)")
    db.execute("INSERT INTO archive_player_impact VALUES(1,'2025-26',5,5,1,4)")
    try:
        yield db
    finally:
        db.close()


def test_borrowed_impact_reader_remains_usable(impact_database, monkeypatch):
    def unexpected_open(*args, **kwargs):
        raise AssertionError("Borrowed reader must not open another connection")
    monkeypatch.setattr(archive, "_connect", unexpected_open)
    result = archive.get_player_impact(1, "2025-26", connection=impact_database)
    assert result["plus_minus_per_game"] == 4 and result["impact_complete"] is True
    assert impact_database.execute("SELECT count(*) FROM archive_player_impact").fetchone()[0] == 1


def test_career_coverage_uses_the_same_borrowed_reader(impact_database, monkeypatch):
    def career(player_id, *, connection):
        assert connection is impact_database and player_id == 1
        return SimpleNamespace(gp_total=5)
    monkeypatch.setattr(archive, "get_player_career_stats", career)
    result = archive.get_player_impact(1, "Career", connection=impact_database)
    assert result["impact_complete"] is True
    assert impact_database.execute("SELECT 1").fetchone()[0] == 1


def test_advanced_closes_only_its_own_reader(impact_database, monkeypatch):
    opened = []
    def connect():
        opened.append(impact_database)
        return impact_database
    monkeypatch.setattr(archive, "_connect", connect)
    monkeypatch.setattr(archive, "_bref_player_id", lambda db, player: "sample")
    value = archive.get_player_archive_advanced(1, "2025-26")
    assert value.plus_minus_per_game == 4 and value.impact_complete is True
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        impact_database.execute("SELECT 1")
