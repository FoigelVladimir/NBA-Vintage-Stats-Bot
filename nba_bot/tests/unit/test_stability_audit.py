"""Regressions for the stability audit and bounded archive repairs."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest
from unittest.mock import AsyncMock, MagicMock
from contextlib import asynccontextmanager

from bot.database.career_integrity import CAREER_FIELDS, clean_career_record


@pytest.mark.asyncio
@pytest.mark.parametrize("season, permanent", [(None, False), ("2026-27", False), ("2025-26", True)])
async def test_roster_requests_correct_season_and_expires_active_cache(monkeypatch, season, permanent):
    from bot.services import nba_api_adapter
    adapter = nba_api_adapter.NBAApiAdapter()
    response = {"resultSets": [{"name": "CommonTeamRoster", "headers": ["PLAYER_ID", "PLAYER"],
                              "rowSet": [[1, "Player"]]}]}
    endpoint = MagicMock()
    endpoint.return_value.get_dict.return_value = response
    monkeypatch.setattr(nba_api_adapter.commonteamroster, "CommonTeamRoster", endpoint)
    async def execute(callback):
        return callback()
    monkeypatch.setattr(adapter, "_execute_with_resilience", execute)
    roster = await adapter.get_team_roster(1610612737, season)
    if season == '2025-26':
        assert roster is None  # Missing historical snapshot must not call current API.
        endpoint.assert_not_called()
        return
    assert roster.season == (season or "2026-27")
    assert endpoint.call_args.kwargs["season"] == roster.season
    entry = next(iter(adapter.cache._cache.values()))
    assert (entry.expires_at is None) == permanent


def test_missing_historical_standings_do_not_claim_preseason():
    from bot.handlers.team import format_standings_text
    from bot.schemas.team import LeagueStandingsDTO
    text = format_standings_text("East", LeagueStandingsDTO(season="2016-17"))
    assert "2016-17" in text
    assert "еще не стартовал" not in text


@pytest.mark.asyncio
async def test_startup_with_empty_database_initializes_archive_and_stops_writer(test_engine, test_session_maker, monkeypatch):
    import main
    from bot.database import session as database
    from bot.database.repositories.archive import ArchiveRepository
    from bot.database.writer import AsyncDatabaseWriter
    from bot.services.player_search import PlayerSearchService

    writer = AsyncDatabaseWriter(test_session_maker)

    @asynccontextmanager
    async def sessions():
        async with test_session_maker() as session:
            yield session

    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "db_writer", writer)
    monkeypatch.setattr(main, "db_writer", writer)
    monkeypatch.setattr(main, "get_session", sessions)
    search = PlayerSearchService()
    monkeypatch.setattr(main, "player_search_service", search)
    try:
        await main.on_startup()
        assert writer.is_running
        assert search._cached_records == []
        async with sessions() as session:
            assert await ArchiveRepository(session).get_season("2016-17") is None
    finally:
        await writer.stop()
    assert not writer.is_running


def test_zero_scoring_player_has_valid_zero_and_no_attempt_percentages(tmp_path):
    """Undefined percentages are tested against explicit local archive components."""
    from bot.database.archive_read_repository import get_player_career_stats, _Row
    from unittest.mock import patch
    fields = dict(games=3,points=0,rebounds=0,assists=1,minutes=5,steals=0,blocks=0,
        field_goals=0,field_goal_attempts=2,free_throws=0,free_throw_attempts=0,
        three_pointers=0,three_point_attempts=0,season_end_year=1995,team_code='TOT')
    connection = sqlite3.connect(':memory:')
    with patch('bot.database.archive_read_repository._connect', return_value=connection), \
         patch('bot.database.archive_read_repository._bref_player_id', return_value='fixture'), \
         patch('bot.database.archive_read_repository._stat_rows', return_value=[_Row(fields)]):
        career = get_player_career_stats(74)
    assert career.gp_total == 3 and career.pts_total == 0
    assert career.fg_pct == 0.0
    assert career.fg3_pct is None and career.ft_pct is None


@pytest.mark.asyncio
async def test_failed_career_write_is_not_reported_as_success(monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()
    monkeypatch.setattr(adapter, "_get_local_player_row", lambda player_id: None)
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={"resultSets": []}))
    monkeypatch.setattr(adapter, "_upsert_player_career_to_local_db", AsyncMock(side_effect=RuntimeError("Write failed")))
    with pytest.raises(RuntimeError, match="Write failed"):
        await adapter._fetch_career_stats_dict(88888)
    assert await adapter.cache.get(adapter.cache.build_key(88888, "career_raw")) is None


def test_import_rejects_legacy_template_but_preserves_real_zero():
    legacy = dict(id=74, full_name="Derrick Phelps", gp_career=50,
                  pts_career=500, reb_career=200, ast_career=100)
    cleaned = clean_career_record(legacy)
    assert cleaned["id"] == 74
    assert all(cleaned[field] is None for field in CAREER_FIELDS)
    real = dict(gp_career=3, pts_career=0, fg_pct=0, ast_career=1)
    assert clean_career_record(real) == real


def test_import_preserves_verified_coincidence_and_json_payload():
    real = dict(gp_career=50, pts_career=500, reb_career=200, ast_career=100, fg_pct=.4)
    payload = {"resultSets": []}
    real["career_payload"] = json.dumps(payload)
    assert clean_career_record(real)["gp_career"] == 50
    assert clean_career_record(real)["career_payload"] == payload


def test_missing_standings_are_not_generated(monkeypatch):
    from bot.analytics.rules import standings_history
    assert standings_history.get_historical_standings("2016-17", use_db=False) is None


def repair_module():
    root = Path(__file__).resolve().parents[3]
    spec = importlib.util.spec_from_file_location("archive_repair", root / "scripts/repair_verified_archive.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ingest_module():
    path = Path(__file__).resolve().parents[2] / "scripts/ingest_open_nba_db.py"
    spec = importlib.util.spec_from_file_location("nba_archive_ingestion", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failed_download_preserves_source_and_never_generates(tmp_path, monkeypatch):
    module = ingest_module()
    source = tmp_path / "source.sqlite"
    original = b"original source"
    source.write_bytes(original)
    def unavailable(*args, **kwargs):
        raise TimeoutError("Source unavailable")
    monkeypatch.setattr(module.urllib.request, "urlopen", unavailable)
    assert not module.download_and_extract_archive(source)
    assert source.read_bytes() == original
    with pytest.raises(ValueError, match="Synthetic"):
        module.generate_physical_open_nba_db(source)
    assert source.read_bytes() == original


@pytest.mark.asyncio
async def test_small_valid_source_is_not_replaced_by_generated_data(tmp_path, monkeypatch):
    module = ingest_module()
    source = tmp_path / "source.sqlite"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE marker (value TEXT)")
        connection.execute("INSERT INTO marker VALUES ('verified')")
    original = source.read_bytes()
    monkeypatch.setattr(sys, "argv", ["ingest", "--db-path", str(source)])
    monkeypatch.setattr(module, "init_db", AsyncMock())
    migration = AsyncMock(return_value=(0, 0, 0, 0, 0))
    monkeypatch.setattr(module, "migrate_to_nba_bot", migration)
    await module.main()
    migration.assert_awaited_once_with(source)
    assert source.read_bytes() == original


def make_repair_database(path, module):
    # Explicit fixture evidence lives in the same DB as the repair target.
    records = [dict(player_id=player, champion_year=year, season=f'{int(year)-1}-{int(year)%100:02d}',
                    team_id=10+index, team_name=f'Club {index}', player_name=f'Player {player}')
               for index, (player, years) in enumerate(module.VERIFIED_YEARS.items()) for year in sorted(years)]
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE archive_verified_repairs(kind TEXT,record_json TEXT,source_sha256 TEXT)')
        connection.executemany('INSERT INTO archive_verified_repairs VALUES(?,?,?)',
            [('championship', json.dumps(row), 'a'*64) for row in records])
        career = dict(player_id=201146, name='Yi Jianlian', height='7-0', totals=dict(GP=272,PTS=2148,REB=100,AST=100,FG_PCT=.4,FG3_PCT=.3,FT_PCT=.7))
        connection.execute('INSERT INTO archive_verified_repairs VALUES(?,?,?)', ('career',json.dumps(career),'b'*64))
        connection.execute("CREATE TABLE players (id INTEGER PRIMARY KEY, gp_career INTEGER, pts_career REAL, "
                           "reb_career REAL, ast_career REAL, fg_pct REAL, fg3_pct REAL, ft_pct REAL, career_payload TEXT)")
        connection.execute("INSERT INTO players VALUES (1,50,500,200,100,NULL,NULL,NULL,NULL)")
        connection.execute("INSERT INTO players VALUES (2,50,500,200,100,.4,NULL,NULL,NULL)")
        connection.execute("CREATE TABLE season_archives (season_id TEXT PRIMARY KEY, champion_team_id INTEGER)")
        connection.executemany("INSERT INTO season_archives VALUES (?,?)", list({
            (row["season"], row["team_id"]) for row in records
            if row["player_id"] in module.VERIFIED_YEARS
        }))
        connection.execute("CREATE TABLE historical_champion_rosters (season TEXT, champion_year TEXT, "
                           "team_id INTEGER, team_name TEXT, player_id INTEGER, player_name TEXT)")


def test_archive_repair_is_backed_up_bounded_and_idempotent(tmp_path):
    module = repair_module()
    database = tmp_path / "archive.db"
    make_repair_database(database, module)
    plan = module.repair_database(database, tmp_path / "backups")
    assert plan == {"legacy_careers": 1, "missing_championships": 12}
    assert not (tmp_path / "backups").exists()
    result = module.repair_database(database, tmp_path / "backups", apply=True)
    with sqlite3.connect(result["backup"]) as old, sqlite3.connect(database) as repaired:
        assert old.execute("SELECT gp_career FROM players WHERE id=1").fetchone()[0] == 50
        assert repaired.execute("SELECT gp_career FROM players WHERE id=1").fetchone()[0] is None
        assert repaired.execute("SELECT gp_career FROM players WHERE id=2").fetchone()[0] == 50
        assert repaired.execute("SELECT count(*) FROM historical_champion_rosters").fetchone()[0] == 12
    assert module.repair_database(database, tmp_path / "backups", apply=True) == {
        "legacy_careers": 0, "missing_championships": 0,
    }


def test_archive_repair_refuses_inconsistent_champion_before_writing(tmp_path):
    module = repair_module()
    database = tmp_path / "archive.db"
    make_repair_database(database, module)
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE season_archives SET champion_team_id=0")
    with pytest.raises(ValueError, match="disagrees"):
        module.repair_database(database, tmp_path / "backups", apply=True)
    assert not (tmp_path / "backups").exists()


def test_verified_careers_restore_only_matching_identities_with_backup(tmp_path):
    module = repair_module()
    database = tmp_path / "careers.db"
    make_repair_database(database, module)
    with sqlite3.connect(database) as connection:
        connection.execute("ALTER TABLE players ADD COLUMN full_name TEXT")
        connection.execute("ALTER TABLE players ADD COLUMN height TEXT")
        connection.executemany("INSERT INTO players (id,full_name) VALUES (?,?)", [
            (201146, "Yi Jianlian"), (1628367, "Josh Jackson"),
        ])
    result = module.restore_verified_careers(database, tmp_path / "backups", apply=True)
    with sqlite3.connect(result["backup"]) as old, sqlite3.connect(database) as restored:
        assert old.execute("SELECT gp_career FROM players WHERE id=201146").fetchone()[0] is None
        gp, height, payload = restored.execute("SELECT gp_career,height,career_payload FROM players WHERE id=201146").fetchone()
        assert (gp, height) == (272, "7-0")
        assert json.loads(payload)["resultSets"][0]["rowSet"][0][0] == 272
        assert restored.execute("SELECT gp_career FROM players WHERE id=1").fetchone()[0] == 50


@pytest.mark.asyncio
async def test_local_career_payload_preserves_minutes_and_defensive_totals(monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()
    payload = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": ["GP", "PTS", "MIN", "STL", "BLK"],
                              "rowSet": [[272, 2148, 6038, 136, 184]]}]}
    monkeypatch.setattr(adapter, "_get_local_player_row", lambda player_id: dict(is_active=False, career_payload=payload))
    async def no_network(*args, **kwargs):
        raise AssertionError("Verified local totals must not require a network call")
    monkeypatch.setattr(adapter, "_execute_with_resilience", no_network)
    career = await adapter.get_career_stats(201146)
    assert career.min_total == 6038
    assert career.stl_total == 136
    assert career.blk_total == 184


@pytest.mark.asyncio
async def test_incomplete_local_scoring_payload_uses_fetch(monkeypatch):
    from unittest.mock import AsyncMock
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()
    headers = ["GP", "PTS", "MIN", "FGA", "FG_PCT"]
    incomplete = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": headers,
                                 "rowSet": [[10, 100, 0, 0, 0]]}]}
    complete = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": headers,
                               "rowSet": [[10, 100, 200, 80, .5]]}]}
    monkeypatch.setattr(adapter, "_get_local_player_row", lambda player_id: dict(is_active=False, career_payload=incomplete))
    fetch = AsyncMock(return_value=complete)
    monkeypatch.setattr(adapter, "_fetch_career_stats_dict", fetch)
    career = await adapter.get_career_stats(406)
    fetch.assert_not_awaited()
    from bot.database.archive_read_repository import get_player_career_stats
    assert career == get_player_career_stats(406)
    assert career.min_total > 200
