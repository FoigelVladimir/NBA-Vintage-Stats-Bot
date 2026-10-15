"""The existing archive index changes the access plan, not selected game facts."""

import sqlite3

from bot.database import archive_read_repository, primary_history


def test_game_log_index_preserves_competition_season_and_order(tmp_path, monkeypatch):
    path = tmp_path / "history.sqlite"
    columns = (
        "observation_id INTEGER PRIMARY KEY, season_end_year INTEGER, player_id TEXT, "
        "source_id TEXT, source_competition_label TEXT, game_date TEXT, game_id TEXT, "
        "raw_values_json TEXT, minutes_raw TEXT, field_goals_made INTEGER, "
        "field_goals_attempted INTEGER, points INTEGER, rebounds INTEGER, "
        "assists INTEGER, steals INTEGER, blocks INTEGER"
    )
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE candidate_game_player_observation (" + columns + ")")
        base = [2016, "100", "eoin_v515", "Regular Season", "2015-11-01",
                "0021500001", "{}", "20:00", 4, 8, 10, 3, 2, 1, 0]
        for number in range(1, 7):
            values = base.copy()
            if number == 2:
                values[4:6] = ["2015-11-02", "0021500002"]
            elif number == 3:
                values[3] = "Playoffs"
            elif number == 4:
                values[7] = "DNP"
            elif number == 5:
                values[2] = "another_source"
            elif number == 6:
                values[0] = 2001
            db.execute("INSERT INTO candidate_game_player_observation VALUES (" +
                       ",".join("?" for _ in range(16)) + ")", [number, *values])
    monkeypatch.setattr(archive_read_repository, "_database_path", lambda: path)
    before = primary_history.game_log(100, "2015-16")
    assert [row.game_id for row in before] == ["0021500002", "0021500001"]
    with sqlite3.connect(path) as db:
        db.execute("CREATE INDEX ix_candidate_game_player ON "
                   "candidate_game_player_observation(season_end_year,player_id,game_id)")
    assert primary_history.game_log(100, "2015-16") == before
    assert primary_history.game_log(100, "2026-27") == []
