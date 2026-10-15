"""Evidence boundaries and reversible historical maintenance on tiny databases."""
import importlib.util
import sqlite3
from pathlib import Path

import pytest
from bot.database.archive_read_repository import _bref_player_id
from bot.domain.historical_evidence import (
    confirmed_average,
    historical_number,
    unique_jersey,
)
from bot.schemas.team import TeamSeasonAppearanceDTO


@pytest.mark.parametrize("value", [None, "NA", "N/A", "", "nan", "inf"])
def test_unknown_or_nonfinite_number_is_not_zero(value):
    assert historical_number(value) is None


def test_season_average_requires_complete_denominator():
    assert confirmed_average(100, 2, 2) == 50
    assert confirmed_average(100, 2, 82) is None
    assert confirmed_average(0, 2, 2) == 0


def test_jersey_preserves_zero_and_double_zero_and_rejects_conflict():
    assert unique_jersey(["0", "0", None]) == "0"
    assert unique_jersey(["00", "00"]) == "00"
    assert unique_jersey(["0", "00"]) is None
    assert unique_jersey(["—", None]) is None


def test_conflicting_confirmed_identity_never_chooses_first():
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE archive_player_id_crosswalk(bref_player_id TEXT,nba_person_id INTEGER,mapping_status TEXT)")
        db.executemany("INSERT INTO archive_player_id_crosswalk VALUES(?,123,'verified_biography_match')", [("one01",), ("two01",)])
        assert _bref_player_id(db, 123) is None
        db.execute("DELETE FROM archive_player_id_crosswalk WHERE bref_player_id='two01'")
        assert _bref_player_id(db, 123) == "one01"
        db.execute("INSERT INTO archive_player_id_crosswalk VALUES('one01',456,'verified_biography_match')")
        assert _bref_player_id(db, 123) is None


def test_legacy_name_candidate_does_not_displace_proved_identity(tmp_path, monkeypatch):
    from bot.database import archive_identity
    path = tmp_path / 'identities.sqlite'
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE archive_player_id_crosswalk(bref_player_id TEXT,nba_person_id INTEGER,mapping_status TEXT)")
        db.executemany("INSERT INTO archive_player_id_crosswalk VALUES(?,?,?)", [
            ('proved01',123,'verified_biography_match'), ('name01',123,'unique_name_candidate'),
            ('first01',456,'unique_name_candidate'), ('second01',456,'unique_name_candidate'),
            ('single01',789,'unique_name_candidate')])
    monkeypatch.setattr(archive_identity, 'fingerprint_links', lambda _: frozenset())
    assert archive_identity.unverified_source_ids(str(path)) == {789: archive_identity.internal_id('single01')}


def test_resolver_rejects_two_confirmed_subjects_for_one_nba_id():
    from bot.database.archive_identity import resolve_archive_player_id
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE candidate_player(bref_player_id TEXT)")
        db.execute("INSERT INTO candidate_player VALUES('one01')")
        db.execute("CREATE TABLE archive_player_id_crosswalk(bref_player_id TEXT,nba_person_id INTEGER,mapping_status TEXT)")
        db.executemany("INSERT INTO archive_player_id_crosswalk VALUES(?,123,'verified_biography_match')", [("one01",), ("two01",)])
        with pytest.raises(ValueError, match='conflicting confirmed archive subjects'):
            resolve_archive_player_id(db, 'one01')


def repair_module():
    path = Path(__file__).resolve().parents[2] / "scripts/repair_remaining_history.py"
    spec = importlib.util.spec_from_file_location("remaining_history", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_repair_atomic_conflict_repeat_and_rollback(tmp_path):
    path = tmp_path / "repair.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE archive_team_season_metadata(season TEXT,team_id INTEGER,city TEXT,PRIMARY KEY(season,team_id))")
        version = db.execute("PRAGMA schema_version").fetchone()[0]
    row = dict(season="1946-47", team_id=-123, city="Toronto")
    plan = dict(database=str(path), schema_version=version, changes=[dict(table="archive_team_season_metadata", key=dict(season="1946-47", team_id=-123), before=None, after=row)])
    module = repair_module()
    await module.apply(plan)
    await module.apply(plan)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM archive_team_season_metadata").fetchone()[0] == 1
    await module.apply(plan, rollback=True)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM archive_team_season_metadata").fetchone()[0] == 0
        db.execute("INSERT INTO archive_team_season_metadata VALUES('1946-47',-123,'changed')")
    with pytest.raises(ValueError, match="row changed"):
        await module.apply(plan)


@pytest.mark.asyncio
async def test_late_precondition_failure_rolls_back_whole_portion(tmp_path):
    path = tmp_path / 'atomic.sqlite'
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE archive_team_season_metadata(season TEXT,team_id INTEGER,city TEXT,PRIMARY KEY(season,team_id))")
        db.execute("INSERT INTO archive_team_season_metadata VALUES('1946-47',2,'concurrent change')")
        version = db.execute('PRAGMA schema_version').fetchone()[0]
    changes = [dict(table='archive_team_season_metadata', key=dict(season='1946-47',team_id=tid),
                    before=None, after=dict(season='1946-47',team_id=tid,city='Proved'), group='one subject') for tid in (1,2)]
    with pytest.raises(ValueError, match='row changed'):
        await repair_module().apply(dict(database=str(path),schema_version=version,changes=changes))
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT count(*) FROM archive_team_season_metadata WHERE team_id=1').fetchone()[0] == 0


def test_source_qualified_team_id_is_supported():
    from datetime import datetime, timezone
    value = TeamSeasonAppearanceDTO(season="1946-47",season_type="Regular Season",team_id=-123,
        team_name="Toronto Huskies",team_tri="TRH",player_id=-456,player_name="Known source subject",
        games_played=10,source="bref_v56",source_version="56",fetched_at=datetime.now(timezone.utc),coverage_status="partial")
    assert value.team_id == -123
    with pytest.raises(ValueError):
        TeamSeasonAppearanceDTO.model_validate(value.model_dump() | {"team_id": 0})


def test_jersey_is_specific_to_team_season_and_conflicts_remain_unknown(tmp_path, monkeypatch):
    from bot.database import archive_read_repository, season_player_context
    path = tmp_path / "jerseys.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE nba_stats_player_boxscores(person_id INTEGER,team_id INTEGER,season INTEGER,season_type_id TEXT,jersey_num TEXT)")
        db.executemany("INSERT INTO nba_stats_player_boxscores VALUES(?,?,?,?,?)", [
            (123,1,2024,'2','00'),(123,2,2024,'2','0'),(123,1,2025,'2','7'),(124,1,2024,'2','0'),(124,1,2024,'2','00')])
    monkeypatch.setattr(archive_read_repository, "_connect", lambda **kwargs: archive_read_repository.sqlite3.connect(path))
    assert season_player_context.jerseys_for([123,124,-123], 1, '2023-24') == {123: '00'}
    assert season_player_context.jerseys_for([123], 2, '2023-24') == {123: '0'}
    assert season_player_context.jerseys_for([123], 1, '2024-25') == {123: '7'}


def test_partial_rating_never_displays_fake_zero_or_league_rank():
    from bot.presentation.formatters.team import format_team_ratings_table
    from bot.schemas.team import TeamAdvancedStatsDTO
    teams = [TeamAdvancedStatsDTO(team_id=1,team_name='Known',team_abbreviation='AAA',ortg=100),
             TeamAdvancedStatsDTO(team_id=-2,team_name='Unknown',team_abbreviation='BBB')]
    rendered = format_team_ratings_table(teams, metric='ortg', season='1948-49')
    assert '#1' not in rendered and '#2' not in rendered
    assert '0.0' not in rendered.replace('100.0','')
    assert 'при неполном покрытии' in rendered
    from bot.handlers.team import format_team_stats_text
    screen = format_team_stats_text('Unknown', teams[1], '1948-49')
    assert 'None' not in screen and '0.0' not in screen and 'не подтверждён' in screen
