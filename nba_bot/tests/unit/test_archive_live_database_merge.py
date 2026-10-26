"""Offline branch reconciliation preserves archive facts and live references."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3

import pytest


@pytest.fixture
def merger():
    path = Path(__file__).resolve().parents[3] / 'scripts/merge_archive_live_database.py'
    spec = importlib.util.spec_from_file_location('database_merge', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def inputs(tmp_path):
    archive, live = [tmp_path / name for name in ('archive.sqlite', 'live.sqlite')]
    for path in (archive, live):
        with sqlite3.connect(path) as db:
            db.executescript('''
                CREATE TABLE user_preferences(id INTEGER PRIMARY KEY,value TEXT);
                INSERT INTO user_preferences VALUES(1,'same');
                CREATE TABLE data_snapshots(id INTEGER PRIMARY KEY,payload TEXT,content_sha256 TEXT);
                CREATE TABLE sync_jobs(id INTEGER PRIMARY KEY,data_key TEXT UNIQUE,
                    state TEXT,updated_at TEXT,next_attempt_at TEXT,lease_owner TEXT,lease_until TEXT);
                CREATE TABLE teams(id INTEGER PRIMARY KEY,conference TEXT,division TEXT);
                INSERT INTO teams VALUES(1,'','');
                INSERT INTO sync_jobs VALUES(1,'board','failed','2026-10-08 01:00','2026-10-08 04:00',NULL,NULL);
                CREATE TABLE archive_test(id INTEGER PRIMARY KEY,value TEXT);
            ''')
            db.execute('INSERT INTO archive_test VALUES(1,?)', ('new' if path == archive else 'old',))
            body = json.dumps({'phase_reference': {'snapshot_id': 1}}) if path == live else '{}'
            db.execute('INSERT INTO data_snapshots VALUES(1,?,?)', (body,hashlib.sha256(body.encode()).hexdigest()))
    with sqlite3.connect(live) as db:
        db.executescript('''
            CREATE TABLE live_player_games(game_id TEXT,player_id INTEGER,snapshot_id INTEGER,
                PRIMARY KEY(game_id,player_id));
            CREATE TABLE live_player_seasons(player_id INTEGER,season TEXT,competition TEXT,
                PRIMARY KEY(player_id,season,competition));
            CREATE TABLE current_team_metadata_evidence(team_id INTEGER,field TEXT,value TEXT,
                PRIMARY KEY(team_id,field));
            INSERT INTO live_player_games VALUES('0022600001',10,1);
            INSERT INTO current_team_metadata_evidence VALUES(1,'conference','East');
            UPDATE sync_jobs SET updated_at='2026-10-08 03:00',next_attempt_at='2026-10-08 03:30';
        ''')
    return archive,live,tmp_path/'candidate.sqlite'


def test_combines_archive_and_live_without_changing_inputs(merger, inputs):
    archive,live,output=inputs
    before=[merger.digest_file(p) for p in (archive,live)]
    result=merger.merge(*inputs)
    assert result['snapshot_id_offset']==1
    assert before==[merger.digest_file(p) for p in (archive,live)]
    with sqlite3.connect(output) as db:
        assert db.execute('SELECT value FROM archive_test').fetchone()[0]=='new'
        assert db.execute('SELECT snapshot_id FROM live_player_games').fetchone()[0]==2
        payload,digest=db.execute('SELECT payload,content_sha256 FROM data_snapshots WHERE id=2').fetchone()
        assert json.loads(payload)['phase_reference']['snapshot_id']==2
        assert hashlib.sha256(payload.encode()).hexdigest()==digest


def test_preserves_recent_player_games_and_remaps_snapshot_reference(merger, inputs):
    archive, live, output = inputs
    with sqlite3.connect(live) as db:
        db.executescript('''
            CREATE TABLE player_game_log_records(game_id TEXT, player_id INTEGER, snapshot_id INTEGER,
                PRIMARY KEY(game_id,player_id));
            CREATE INDEX ix_recent_test ON player_game_log_records(player_id);
            INSERT INTO player_game_log_records VALUES('0022600001',10,1);
        ''')
    before = merger.digest_file(live)
    merger.merge(*inputs)
    assert merger.digest_file(live) == before
    with sqlite3.connect(output) as db:
        assert db.execute('SELECT snapshot_id FROM player_game_log_records').fetchone()[0] == 2
        assert db.execute("SELECT name FROM sqlite_master WHERE name='ix_recent_test'").fetchone()
        assert db.execute('SELECT next_attempt_at FROM sync_jobs').fetchone()[0]=='2026-10-08 04:00'
        assert db.execute('SELECT conference FROM teams').fetchone()[0]=='East'


@pytest.mark.parametrize('change,reason',[
    ("UPDATE user_preferences SET value='other'",'preferences'),
    ("UPDATE sync_jobs SET lease_owner='worker'",'leases'),
    ("UPDATE sync_jobs SET state='running'",'leases'),
    ("UPDATE teams SET conference='West'",'metadata'),
    ('CREATE TABLE live_player_games(id INTEGER)','already contains'),
])
def test_rejects_unreviewed_conflicts(merger,inputs,change,reason):
    archive,live,output=inputs
    with sqlite3.connect(archive) as db:
        db.execute(change)
    before=[merger.digest_file(p) for p in (archive,live)]
    with pytest.raises(ValueError,match=reason):
        merger.merge(*inputs)
    assert before==[merger.digest_file(p) for p in (archive,live)]


def test_never_overwrites_existing_output(merger,inputs):
    inputs[2].write_text('keep')
    with pytest.raises(ValueError,match='new output'):
        merger.merge(*inputs)
    assert inputs[2].read_text()=='keep'


def test_remaps_proof_hash_to_rebuilt_snapshot(merger,inputs):
    with sqlite3.connect(inputs[1]) as db:
        old_hash=db.execute('SELECT content_sha256 FROM data_snapshots WHERE id=1').fetchone()[0]
        payload=json.dumps({'phase_reference': {'snapshot_id':1,'sha256':old_hash}})
        db.execute('INSERT INTO data_snapshots VALUES(2,?,?)',(payload,hashlib.sha256(payload.encode()).hexdigest()))
    merger.merge(*inputs)
    with sqlite3.connect(inputs[2]) as db:
        proof=json.loads(db.execute('SELECT payload FROM data_snapshots WHERE id=3').fetchone()[0])['phase_reference']
        assert proof['snapshot_id']==2
        assert proof['sha256']==db.execute('SELECT content_sha256 FROM data_snapshots WHERE id=2').fetchone()[0]


def test_merged_standings_keep_freshness_and_archive_explanations():
    from datetime import datetime, timezone
    from bot.handlers.team import format_standings_text
    from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
    entry=TeamStandingEntryDTO(team_id=1610612738,team_name='Celtics',
                              abbreviation='BOS',conference='East')
    standings=LeagueStandingsDTO(season='2026-27',east=[entry],results_available=False,
                                fetched_at=datetime(2026,10,8,4,tzinfo=timezone.utc),is_stale=True)
    text=format_standings_text('East',standings)
    assert '08.10.2026 07:00 МСК' in text
    assert 'устарели' not in text
    assert 'МСК' in text
    assert 'ещё не подтверждены' in text
    assert 'официальный порядок не подтверждён' not in text
    assert '№' in text
    assert 'None-None' not in text


@pytest.mark.asyncio
@pytest.mark.parametrize('wins',[0,1])
async def test_membership_replaces_only_unplayed_standings(monkeypatch,wins):
    from datetime import datetime,timedelta,timezone
    from types import SimpleNamespace
    from unittest.mock import AsyncMock,MagicMock
    from bot.services.local_stats_provider import LocalStatsProvider
    from bot.schemas.team import LeagueStandingsDTO,TeamStandingEntryDTO
    monkeypatch.setattr('bot.services.local_stats_provider.current_season',lambda:'2026-27')
    entry=TeamStandingEntryDTO(team_id=1610612738,team_name='Celtics',
                              abbreviation='BOS',conference='East',wins=wins,losses=0)
    live=LeagueStandingsDTO(season='2026-27',east=[entry])
    membership=LeagueStandingsDTO(season='2026-27',east=[entry.model_copy(update={'wins':None,'losses':None})],
                                 results_available=False)
    now=datetime.now(timezone.utc)
    snapshot=SimpleNamespace(payload={'value':live.model_dump(mode='json')},
                             fresh_until=now+timedelta(hours=1),fetched_at=now,snapshot_id=7)
    factory=MagicMock()
    factory.return_value.__aenter__=AsyncMock(return_value=MagicMock())
    factory.return_value.__aexit__=AsyncMock(return_value=False)
    monkeypatch.setattr('bot.services.local_stats_provider.SyncRepository',
                        lambda session:SimpleNamespace(latest=AsyncMock(return_value=snapshot),
                                                       regular_final_records=AsyncMock(return_value=[])))
    provider=LocalStatsProvider(session_factory=factory)
    provider._legacy=AsyncMock(return_value=membership)
    result=await provider.get_standings('2026-27')
    assert result.results_available is bool(wins)
    assert result.east[0].wins==(wins if wins else None)
    assert result.snapshot_id==(7 if wins else None)


@pytest.mark.asyncio
@pytest.mark.parametrize('period',['2025-26','2026-27'])
async def test_team_card_uses_only_current_results(monkeypatch,period):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from bot.handlers import team as handler
    from bot.database.models import Team
    from bot.keyboards.team import TeamNavCallback
    from bot.schemas.team import LeagueStandingsDTO,TeamStandingEntryDTO
    from tests.conftest import create_mock_callback
    monkeypatch.setattr(handler,'current_season',lambda:'2026-27')
    monkeypatch.setattr('bot.services.finance.team_finance_card_block',AsyncMock(return_value=''))
    entry=TeamStandingEntryDTO(team_id=1610612738,team_name='Celtics',
                              abbreviation='BOS',conference='East',rank=2,wins=10,losses=5)
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    provider=SimpleNamespace(get_standings=AsyncMock(return_value=LeagueStandingsDTO(season=period,east=[entry])),
        get_team_metadata=AsyncMock(side_effect=StatsServiceUnavailableError("No metadata")))
    monkeypatch.setattr(handler,'stats_provider',provider)
    repo=SimpleNamespace(get_by_id=AsyncMock(return_value=Team(id=1610612738,
        full_name='Boston Celtics',abbreviation='BOS',conference='East',division='Atlantic')))
    data=TeamNavCallback(action='card',team_id=1610612738,conference='East')
    callback=create_mock_callback(data.pack())
    await handler.callback_team_card(callback,data,repo)
    edit=callback.message.edit_text if callback.message.edit_text.called else callback.message.edit_caption
    text=edit.call_args.kwargs.get('text') or edit.call_args.kwargs.get('caption') or ''
    assert ('10-5' in text)==(period=='2026-27')
    assert ('#2' in text)==(period=='2026-27')
