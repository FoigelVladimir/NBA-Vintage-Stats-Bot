import pytest
from sqlalchemy import create_engine

from bot.database.history_read_indexes import ensure_history_read_indexes


@pytest.mark.parametrize("table,columns,where,arguments", [
    ("bref_player_season_info", "player_id TEXT, lg TEXT, season TEXT, value TEXT", "player_id=? AND lg=?", ("subject", "NBA")),
    ("bref_player_season_info", "player_id TEXT, lg TEXT, season TEXT, value TEXT", "season=? AND lg=?", ("2016", "NBA")),
    ("bref_advanced", "season TEXT, player_id TEXT, value TEXT", "season=? AND player_id=?", ("2016", "subject")),
    ("bref_advanced", "season TEXT, player_id TEXT, value TEXT", "season=?", ("2016",)),
    ("bref_player_play_by_play", "season TEXT, player_id TEXT, value TEXT", "season=? AND player_id=?", ("2016", "subject")),
    ("historical_honors_rosters", "player_id TEXT, value TEXT", "player_id=?", ("subject",)),
    ("historical_season_awards", "player_id TEXT, value TEXT", "player_id=?", ("subject",)),
    ("archive_event_awards", "player_id TEXT, event TEXT, season TEXT, value TEXT", "player_id=? AND event=?", ("subject", "mvp")),
    ("archive_all_star_selections", "player_id TEXT, season TEXT, value TEXT", "player_id=?", ("subject",)),
    ("candidate_draft_pick", "bref_player_id TEXT, value TEXT", "bref_player_id=?", ("subject",)),
])
def test_indexes_preserve_facts_and_remove_archive_table_scans(tmp_path, table, columns, where, arguments):
    engine = create_engine("sqlite:///" + (tmp_path / "history.sqlite").as_posix())
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE TABLE "{table}" ({columns})')
            connection.exec_driver_sql("CREATE TABLE schema_version (version INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO schema_version VALUES (3)")
            names = [column.split()[0] for column in columns.split(",")]
            names = [name.strip() for name in names]
            records = []
            for number in range(1000):
                records.append(tuple(
                    "2000" if name == "season" else "NBA" if name == "lg" else "mvp" if name == "event"
                    else "other" if name.endswith("player_id") else str(number)
                    for name in names
                ))
            # Duplicate source records and an unknown subject must stay intact.
            matching = tuple("2016" if name == "season" else "NBA" if name == "lg" else "mvp" if name == "event"
                             else "subject" if name.endswith("player_id") else "verified"
                             for name in names)
            records += [matching, matching, tuple(None for name in names)]
            connection.exec_driver_sql(f'INSERT INTO "{table}" VALUES ({",".join("?" for name in names)})', records)
            query = f'SELECT rowid,* FROM "{table}" WHERE {where} ORDER BY rowid'
            before = connection.exec_driver_sql(query, arguments).all()
            assert len(before) == 2
            assert any("SCAN" in row[3] for row in connection.exec_driver_sql("EXPLAIN QUERY PLAN " + query, arguments))
            ensure_history_read_indexes(connection)
            assert connection.exec_driver_sql(query, arguments).all() == before
            assert connection.exec_driver_sql(f'SELECT count(*) FROM "{table}"').scalar_one() == len(records)
            plans = connection.exec_driver_sql("EXPLAIN QUERY PLAN " + query, arguments).all()
            assert any("SEARCH" in row[3] and "ix_runtime_" in row[3] for row in plans)
            indexes = connection.exec_driver_sql("SELECT name,sql FROM sqlite_master WHERE type='index'").all()
            ensure_history_read_indexes(connection)
            assert connection.exec_driver_sql("SELECT name,sql FROM sqlite_master WHERE type='index'").all() == indexes
            assert connection.exec_driver_sql("SELECT version FROM schema_version").all() == [(3,)]
    finally:
        engine.dispose()


def test_optional_archives_can_arrive_after_first_startup(tmp_path):
    engine = create_engine("sqlite:///" + (tmp_path / "late-import.sqlite").as_posix())
    try:
        with engine.begin() as connection:
            ensure_history_read_indexes(connection)
            # An incomplete imported table remains readable without an invalid index.
            connection.exec_driver_sql("CREATE TABLE bref_advanced (season TEXT)")
            connection.exec_driver_sql("INSERT INTO bref_advanced VALUES ('2016')")
            ensure_history_read_indexes(connection)
            assert connection.exec_driver_sql("PRAGMA index_list(bref_advanced)").all() == []
            connection.exec_driver_sql("ALTER TABLE bref_advanced ADD COLUMN player_id TEXT")
            ensure_history_read_indexes(connection)
            assert len(connection.exec_driver_sql("PRAGMA index_list(bref_advanced)").all()) == 1
            assert connection.exec_driver_sql("SELECT * FROM bref_advanced").all() == [("2016", None)]
    finally:
        engine.dispose()
