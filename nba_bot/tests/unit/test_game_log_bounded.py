import json
import sqlite3

import pytest

from bot.database import archive_read_repository as archive, primary_history as history
from bot.schemas import stats


def row(game="0021500001", **changes):
    value = dict(season_end_year=2016, game_id=game, game_date="2015-11-01",
                 raw_values_json="{}", minutes_raw="20:30", field_goals_made=4,
                 field_goals_attempted=8, points=10, rebounds=3, assists=2, steals=1, blocks=0)
    value.update(changes)
    return value


def test_cursor_stops_after_valid_games_and_preserves_filters():
    records = [row("0021600001", season_end_year=2017), row(minutes_raw="DNP"),
               row(raw_values_json='{"comment":"inactive"}'), row(game_date=None),
               row(), row(points=99), row("0021500002", season_end_year=2015)]
    consumed = []

    def cursor():
        for value in records:
            consumed.append(value)
            yield value
        raise AssertionError("No later rows should be fetched")

    selected = history._game_log_records(cursor(), "2015-16", 2)
    assert [item[0]["game_id"] for item in selected] == ["0021500001", "0021500002"]
    assert selected[0][2] == 20.5
    assert len(consumed) == 7


def test_malformed_observation_is_not_suppressed():
    with pytest.raises(json.JSONDecodeError):
        history._game_log_records(iter([row(raw_values_json="bad")]), "2015-16", 5)


def test_native_reader_closes_before_dto_construction(monkeypatch):
    closed = []

    class Connection(sqlite3.Connection):
        def close(self):
            closed.append(True)
            return super().close()

    db = sqlite3.connect(":memory:", factory=Connection)
    db.row_factory = sqlite3.Row
    sample = row()
    db.execute("CREATE TABLE candidate_game_player_observation (observation_id INTEGER,"
               "player_id TEXT,source_id TEXT,source_competition_label TEXT," +
               ",".join(sample) + ")")
    db.execute("INSERT INTO candidate_game_player_observation VALUES (" +
               ",".join("?" for _ in range(4 + len(sample))) + ")",
               [1, "100", "eoin_v515", "Regular Season", *sample.values()])
    monkeypatch.setattr(archive, "_connect", lambda *args, **kwargs: db)
    original = stats.GameLogEntryDTO

    def construct(**fields):
        assert closed == [True]
        return original(**fields)

    monkeypatch.setattr(stats, "GameLogEntryDTO", construct)
    result = history.game_log(100, "2015-16", limit=1)
    assert result[0].game_id == "0021500001"
    assert closed == [True]
