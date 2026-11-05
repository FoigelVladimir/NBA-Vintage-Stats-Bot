"""Era nulls, confirmed preseason-only careers, and reversible addressed repairs."""
import importlib.util
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from bot.database.archive_identity import internal_id, resolve_archive_player_id
from bot.database.archive_read_repository import get_player_career_stats
from bot.players.handlers import format_career_view
from bot.schemas.stats import PlayerCareerStatsDTO
from bot.services.active_career_source import (
    CareerAbsenceUnconfirmedError,
    confirms_no_regular_games,
    fetch_active_career,
)


def biography(pid=123, flag="Y", seasons=("12026",)):
    return {"resultSets": [
        {"name": "CommonPlayerInfo", "headers": ["PERSON_ID", "GAMES_PLAYED_FLAG"], "rowSet": [[pid, flag]]},
        {"name": "AvailableSeasons", "headers": ["SEASON_ID"], "rowSet": [[s] for s in seasons]},
    ]}


@pytest.mark.parametrize("seasons,expected", [
    (("12026",), True), (("12025", "12026"), True),
    (("22025", "12026"), False), (("42025",), False),
    ((), False), (("2026",), False), ((None,), False),
])
def test_preseason_only_is_explicit_not_generic_played_flag(seasons, expected):
    assert confirms_no_regular_games(biography(seasons=seasons), 123) is expected


def test_identity_mismatch_and_unknown_flag_cannot_prove_zero():
    assert not confirms_no_regular_games(biography(pid=999), 123)
    assert not confirms_no_regular_games(biography(flag=None), 123)
    assert confirms_no_regular_games(biography(flag="N", seasons=()), 123)


@pytest.mark.asyncio
async def test_empty_validated_career_plus_preseason_only_is_no_regular_games():
    required = ["PLAYER_ID", "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA"]
    responses = iter([{"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": required, "rowSet": []}]}, biography()])

    class Transport:
        _proxy = None

        async def _execute_with_resilience(self, _):
            return next(responses)

    value = await fetch_active_career(Transport(), 123)
    assert value.no_regular_season_games and value.gp_total == 0
    assert value.data_source == "nba_official"


@pytest.mark.asyncio
async def test_missing_response_is_not_confirmed_empty_career():
    responses = iter([{}, biography(flag="Y", seasons=("22026",))])

    class Transport:
        _proxy = None

        async def _execute_with_resilience(self, _):
            return next(responses)

    with pytest.raises(CareerAbsenceUnconfirmedError):
        await fetch_active_career(Transport(), 123)


def archive_fixture(path):
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE archive_player_id_crosswalk(bref_player_id TEXT,nba_person_id TEXT,mapping_status TEXT);
            INSERT INTO archive_player_id_crosswalk VALUES('early01','123','verified_biography_match');
            CREATE TABLE candidate_player(bref_player_id TEXT PRIMARY KEY);
            INSERT INTO candidate_player VALUES('early01');
            CREATE TABLE archive_player_identity(bref_player_id TEXT,internal_id INTEGER);
            CREATE TABLE candidate_player_season_stats(bref_player_id TEXT,league TEXT,season_end_year INTEGER,
                team_code TEXT,games REAL,points REAL,rebounds REAL,assists REAL,minutes REAL,
                steals REAL,blocks REAL,field_goals REAL,field_goal_attempts REAL,
                three_pointers REAL,three_point_attempts REAL,free_throws REAL,free_throw_attempts REAL);
            INSERT INTO candidate_player_season_stats VALUES('early01','BAA',1949,'AAA',10,100,NULL,30,NULL,NULL,NULL,40,80,NULL,NULL,20,30);
            INSERT INTO candidate_player_season_stats VALUES('early01','NBA',1950,'TOT',20,200,NULL,60,NULL,NULL,NULL,80,160,NULL,NULL,40,60);
            INSERT INTO candidate_player_season_stats VALUES('early01','NBA',1950,'AAA',8,80,NULL,24,NULL,NULL,NULL,32,64,NULL,NULL,16,24);
            INSERT INTO candidate_player_season_stats VALUES('early01','NBA',1950,'BBB',12,120,NULL,36,NULL,NULL,NULL,48,96,NULL,NULL,24,36);
        """)


def test_early_career_survives_null_rebounds_and_does_not_double_count_tot(tmp_path):
    path = tmp_path / "archive.sqlite"
    archive_fixture(path)
    value = get_player_career_stats(123, database_path=path)
    assert value.gp_total == 30 and value.pts_total == 300 and value.ast_total == 90
    assert value.reb_total is None and value.reb_per_game is None and value.min_total is None
    assert value.fg_pct == .5 and value.fg3_pct is None
    assert value.covered_seasons == ("1948-49", "1949-50")
    screen = format_career_view(SimpleNamespace(name="Early player"), value)
    assert "—" in screen and "1948-49, 1949-50" not in screen and value.coverage_note not in screen


def test_unverified_positive_identity_gets_stable_separate_source_card(tmp_path):
    path = tmp_path / "identity.sqlite"
    archive_fixture(path)
    with sqlite3.connect(path) as db:
        db.row_factory = sqlite3.Row
        db.execute("UPDATE archive_player_id_crosswalk SET mapping_status='unique_name_candidate'")
        assert resolve_archive_player_id(db, "early01") == internal_id("early01")


def load_script(name):
    path = Path(__file__).resolve().parents[2] / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_from_left_caption_excludes_staff_without_hiding_following_players():
    importer = load_script("import_official_guide")
    caption = "1949-50 NBA CHAMPION MINNEAPOLIS LAKERS\nFrom Left: Slater Martin, Head Coach John Kundla, Bud Grant, George Mikan.\nFINAL STANDINGS\nTEAM DATA"
    assert [r[2] for r in importer.parse_champion_caption(caption)] == ["Slater Martin", "Bud Grant", "George Mikan"]
    assert list(importer.parse_champion_caption("1949-50 NBA CHAMPION MINNEAPOLIS LAKERS\nUnlabelled names")) == []


@pytest.mark.asyncio
async def test_addressed_apply_idempotence_compare_and_rollback(tmp_path):
    repair = load_script("repair_history_coverage")
    path = tmp_path / "repair.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE historical_honors_rosters(id INTEGER PRIMARY KEY,player_id INTEGER); INSERT INTO historical_honors_rosters VALUES(1,0);")
        schema = db.execute("PRAGMA schema_version").fetchone()[0]
    plan = dict(database=str(path), schema_version=schema, changes=[dict(
        table="historical_honors_rosters", key={"id": 1}, before={"id": 1, "player_id": 0}, after={"id": 1, "player_id": -10})])
    await repair.apply_plan(plan)
    await repair.apply_plan(plan)
    await repair.apply_plan(plan, rollback=True)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT player_id FROM historical_honors_rosters").fetchone()[0] == 0
        db.execute("UPDATE historical_honors_rosters SET player_id=999")
    with pytest.raises(ValueError, match="row changed"):
        await repair.apply_plan(plan)


def test_legacy_career_snapshot_still_validates():
    value = PlayerCareerStatsDTO.model_validate({"gp_total": 12, "reb_total": 0, "reb_per_game": 0})
    assert value.reb_total == 0 and value.reb_per_game == 0 and value.covered_seasons == ()


def test_contract_screen_and_formatter_removed():
    import bot.players.handlers as player
    import bot.services.finance as finance
    assert not hasattr(finance, "contract_text")
    assert 'callback_data.action == "contract"' not in Path(player.__file__).read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_missing_career_with_independent_preseason_only_evidence_is_explicit():
    responses = iter([{}, biography()])
    class Transport:
        _proxy = None
        async def _execute_with_resilience(self, _):
            return next(responses)
    result = await fetch_active_career(Transport(), 123)
    assert result.no_regular_season_games
    assert result.no_games_evidence == "official_identity_and_available_seasons"
    assert result.coverage_note not in format_career_view(SimpleNamespace(name="Checked"), result)
    assert "Пока не сыграл" in format_career_view(SimpleNamespace(name="Checked"), result)


@pytest.mark.asyncio
async def test_removed_action_answers_without_accessing_providers():
    import inspect
    from unittest.mock import AsyncMock

    import bot.players.handlers as player
    callback = SimpleNamespace(answer=AsyncMock())
    data = SimpleNamespace(player_id=123, action="contract", back_to="menu")
    await inspect.unwrap(player.handle_player_nav_callback)(callback, data, services=SimpleNamespace())
    callback.answer.assert_awaited_once_with("Раздел недоступен в этой версии", show_alert=True)


@pytest.mark.asyncio
async def test_career_refresh_rollback_removes_only_matching_observation(tmp_path):
    import json
    refresh = load_script("refresh_missing_careers")
    database = tmp_path / "snapshots.sqlite"
    responses = [{"source": "nba_stats", "sha256": "evidence"}]
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,kind TEXT,data_key TEXT,payload TEXT,fetched_at TEXT)")
        db.execute("INSERT INTO data_snapshots VALUES(1,'get_career_stats','career',?,'2026-10-11 00:00:00')", (json.dumps({"responses": responses}),))
        db.execute("INSERT INTO data_snapshots VALUES(2,'other','keep','{}','2026-10-11 00:00:00')")
    journal = tmp_path / "journal.json"
    journal.write_text(json.dumps(dict(database=str(database), results=[dict(snapshot_id=1,
        data_key="career", responses=responses, fetched_at="2026-10-11T00:00:00+00:00")])), encoding="utf-8")
    await refresh.rollback_refresh(journal)
    await refresh.rollback_refresh(journal)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT id FROM data_snapshots").fetchall() == [(2,)]
