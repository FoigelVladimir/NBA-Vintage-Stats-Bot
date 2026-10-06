"""Untrusted physical archives are rejected before any target DB access."""
import sqlite3

import pytest
from scripts.ingest_open_nba_db import migrate_to_nba_bot, verify_sqlite_file


@pytest.mark.asyncio
async def test_fabricated_archive_rejected_and_original_kept(tmp_path):
    path = tmp_path / "archive.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE game_history (box_score_json TEXT)")
        db.execute("INSERT INTO game_history VALUES (?)",
                   ('{"meta":"Authentic physical historical NBA database protocol record"}',))
    original = path.read_bytes()
    assert not verify_sqlite_file(path)
    with pytest.raises(ValueError, match="Untrusted"):
        await migrate_to_nba_bot(path)
    assert path.read_bytes() == original


def test_sqlite_header_alone_does_not_make_fabricated_content_acceptable(tmp_path):
    path = tmp_path / "clean.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE game_history (box_score_json TEXT)")
        db.execute("INSERT INTO game_history VALUES ('{}')")
    assert verify_sqlite_file(path)  # format guard, not independent certification
