"""Last-game reads keep facts and return all pooled leases, including failures."""
import json
import sqlite3
from contextlib import closing

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from bot.database import archive_read_repository as archive, season_player_context as ctx
from bot.database import season_benchmarks, session
from bot.database.archive_reader_pool import _pools


@pytest.fixture(params=[False, True], ids=["legacy", "indexed"])
def history(tmp_path, monkeypatch, request):
    path = tmp_path / "history.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE candidate_game_player_observation (
                season_end_year INTEGER, player_id TEXT, source_id TEXT,
                source_competition_label TEXT, game_date TEXT, game_id TEXT,
                team_id INTEGER, raw_values_json TEXT, points REAL,
                field_goals_made REAL, rebounds REAL, minutes_raw TEXT);
            CREATE TABLE archive_team_season_identity (
                season TEXT, team_id INTEGER, team_tricode TEXT);
            INSERT INTO archive_team_season_identity VALUES ('2015-16',1,'LAL');
            CREATE TABLE candidate_player_season_stats (position TEXT);
        """)
        if request.param:
            db.execute("CREATE INDEX ix_candidate_game_player ON "
                       "candidate_game_player_observation(season_end_year,player_id,game_id)")
        db.commit()
    owner = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    monkeypatch.setattr(session, "engine", owner)
    monkeypatch.setattr(archive, "_bref_player_id", lambda *args: "fixture")
    try:
        yield path, owner.sync_engine
    finally:
        owner.sync_engine.dispose()


def insert(path, **changes):
    values = dict(season_end_year=2016, player_id="100", source_id="eoin_v515",
                  source_competition_label="Regular Season", game_date="2015-11-01",
                  game_id="0021500001", team_id=1, raw_values_json="{}",
                  points=0, field_goals_made=0, rebounds=0, minutes_raw="20")
    values.update(changes)
    with closing(sqlite3.connect(path)) as db:
        db.execute("INSERT INTO candidate_game_player_observation VALUES (" +
                   ",".join("?" for _ in values) + ")", tuple(values.values()))
        db.commit()


@pytest.mark.parametrize("excluded", [
    {"source_id": "another"}, {"source_competition_label": "Playoffs"},
    {"season_end_year": 2001}, {"game_id": "0021600001"}, {"player_id": "101"},
    {"game_date": None}, {"minutes_raw": "0"},
])
def test_last_game_keeps_source_season_participation_and_player(history, excluded):
    path, owner = history
    insert(path)
    insert(path, **({"game_date": "2015-11-20"} | excluded))
    assert ctx.last_game(100, "2015-16") == {"team_tri": "LAL", "date": "2015-11-01"}
    assert _pools[owner][0].pool.checkedout() == 0
    # A completed result is never cached: a new committed game must be visible.
    insert(path, game_date="2015-11-25", game_id="0021500002")
    assert ctx.last_game(100, "2015-16")["date"] == "2015-11-25"
    assert ctx.last_game(100, "2026-27") is None


@pytest.mark.parametrize("kind", ["comment", "ambiguous", "unmapped_team", "bad_json"])
def test_last_game_unknowns_and_exception_release(history, kind):
    path, owner = history
    insert(path)
    if kind == "ambiguous":
        insert(path, team_id=2)
    else:
        insert(path, game_date="2015-11-02", team_id=2 if kind == "unmapped_team" else 1,
               raw_values_json='{"comment":"DNP"}' if kind == "comment" else
               "invalid" if kind == "bad_json" else "{}")
    if kind == "bad_json":
        with pytest.raises(json.JSONDecodeError):
            ctx.last_game(100, "2015-16")
    else:
        assert ctx.last_game(100, "2015-16") is None
    assert _pools[owner][0].pool.checkedout() == 0


def test_identity_and_non_regular_guards(history, monkeypatch):
    path, owner = history
    insert(path)
    monkeypatch.setattr(archive, "_bref_player_id", lambda *args: None)
    assert ctx.position_for(100, 1, "2015-16") is None
    assert ctx.last_game(100, "2015-16") is None
    assert ctx.last_game(-100, "2015-16") is None
    assert ctx.last_game(100, "2015-16", "Playoffs") is None
    assert _pools[owner][0].pool.checkedout() == 0


def test_benchmark_lease_returned_before_cohort(history, monkeypatch):
    _, owner = history
    from bot.database import season_benchmark_generations
    monkeypatch.setattr(season_benchmark_generations, "benchmark_revision", lambda *args: "revision")

    def cohort(*args):
        assert _pools[owner][0].pool.checkedout() == 0
        return {"fixture": "PG"}, {"league": {"PTS": 10}, "PG": {"PTS": 20}}

    monkeypatch.setattr(season_benchmarks, "_season", cohort)
    assert season_benchmarks.get_season_context(100, "2015-16")["benchmarks"]["PTS"]["position"] == 20


def test_empty_jersey_read_returns_lease(history):
    _, owner = history
    assert ctx.jerseys_for([100], 1, "2015-16") == {}
    assert _pools[owner][0].pool.checkedout() == 0
