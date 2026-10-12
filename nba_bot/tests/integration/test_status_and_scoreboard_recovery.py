"""Regressions for actual rejected schedules, catalogue evidence and display."""
from datetime import datetime, timedelta, timezone
import pytest
from test_durable_sync_storage import storage
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.schemas.scoreboard import GameScoreEntryDTO, ScoreboardDTO
from bot.services.sync_sources import observed_fields
from bot.services.local_stats_provider import LocalStatsProvider
from bot.presentation.grid_formatter import format_game_log_header


@pytest.mark.parametrize('separator',['vs.','vs','VS','@'])
def test_consistent_vs_and_complete_names(separator):
    text=format_game_log_header('2026-10-08',f'Los Angeles Lakers {separator} Oklahoma City Thunder','W')
    assert 'Los Angeles Lakers VS Oklahoma City Thunder' in text
    assert '@' not in text and 'vs.' not in text


def board(phase='scheduled',score=0,date='2026-10-08',clock=None,away=2):
    return ScoreboardDTO(date_str=date,games=[GameScoreEntryDTO(game_id='0012600036',
        home_team_id=1,away_team_id=away,home_team_name='Home',away_team_name='Away',
        home_team_tri='AAA',away_team_tri='BBB',status=phase,home_score=score,away_score=score,
        start_time_utc=clock)])


def observation(value,offset):
    body=value.model_dump(mode='json')
    return SnapshotInput(data_key='recovery-day',kind='get_scoreboard',payload={'value':body},
        source='test',source_version='1',source_family='test',coverage_status='complete',
        fetched_at=datetime(2026,10,8,tzinfo=timezone.utc)+timedelta(seconds=offset),known_fields=observed_fields(body))


@pytest.mark.asyncio
async def test_result_retains_attested_time_and_original_observation_age(storage):
    async with storage() as session:
        repo=SyncRepository(session)
        first=(await repo.publish(observation(board(clock='2026-10-09T02:30:00+00:00'),0)))[0]
        result=await repo.publish(observation(board('final',113),1))
        assert result[1]
        saved=await repo.latest('recovery-day')
        assert saved.payload['value']['games'][0]['home_score']==113
        assert saved.payload['value']['games'][0]['start_time_utc'] is not None
        assert saved.fetched_at==datetime(2026,10,8,tzinfo=timezone.utc)+timedelta(seconds=1)
        assert next(iter(saved.payload['retained_fields'].values()))['snapshot_id']==first
        assert not (await repo.publish(observation(board('scheduled'),2)))[1]


@pytest.mark.parametrize('change',[{'date':'2026-10-09'},{'away':3}])
@pytest.mark.asyncio
async def test_schedule_merge_never_attests_wrong_date_or_teams(storage,change):
    async with storage() as session:
        repo=SyncRepository(session)
        await repo.publish(observation(board(clock='2026-10-09T02:30:00+00:00'),0))
        assert not (await repo.publish(observation(board('final',113,**change),1)))[1]


@pytest.mark.asyncio
async def test_missing_result_is_still_rejected(storage):
    async with storage() as session:
        repo=SyncRepository(session)
        await repo.publish(observation(board('final',113,clock='2026-10-09T02:30:00+00:00'),0))
        value=board('final',114)
        value=value.model_copy(update={'games':[value.games[0].model_copy(update={'away_score':None})]})
        assert (await repo.publish(observation(value,1)))[2]=='lost_known_fields'


@pytest.mark.asyncio
async def test_verified_catalogue_has_distinct_retired_and_no_nba_statuses():
    provider=LocalStatsProvider()
    paul=await provider.get_player_bio(101108)
    assert paul.is_active is False and paul.nba_status=='retired'
    from bot.database.archive_read_repository import get_archive_draft
    pick=next(p for p in get_archive_draft(1967).picks if p.player_name=='Dexter Westbrook')
    dexter=await provider.get_player_bio(pick.player_id)
    assert dexter.is_active is False and dexter.nba_status=='never_played_nba'


@pytest.mark.asyncio
async def test_replaced_game_identity_remains_rejected(storage):
    async with storage() as session:
        repo=SyncRepository(session)
        await repo.publish(observation(board(clock='2026-10-09T02:30:00+00:00'),0))
        value=board('final',113)
        value=value.model_copy(update={'games':[value.games[0].model_copy(update={'game_id':'0012609999'})]})
        assert not (await repo.publish(observation(value,1)))[1]


@pytest.mark.asyncio
async def test_official_roster_can_confirm_unknown_but_not_override_retirement(storage):
    from bot.database.models import Player,PlayerStatusEvidence
    from bot.services.player_status_sync import apply_roster_status
    from bot.services.local_stats_provider import current_season
    async with storage() as session:
        for pid,status in [(123,'unknown'),(124,'retired')]:
            session.add(Player(id=pid,full_name=f'Player {pid}',first_name='Player',last_name=str(pid)))
            session.add(PlayerStatusEvidence(player_id=pid,status=status,effective_at='2020-01-01',
                source_url='https://www.nba.com/news/test',source_sha256='a'*64,fetched_at='2020-01-01'))
        await session.commit()
        packet=observation(board(),1).model_copy(update={'kind':'get_team_roster','source_family':'nba',
            'payload':{'value':{'season':current_season(),'team_id':1610612738,'players':[{'player_id':123},{'player_id':124}]}}})
        await apply_roster_status(session,packet,1,'b'*64)
        await session.commit()
        assert (await session.get(PlayerStatusEvidence,123)).status=='active'
        assert (await session.get(PlayerStatusEvidence,124)).status=='retired'
        # Older official response cannot revert a later verified unknown observation.
        evidence=await session.get(PlayerStatusEvidence,123)
        evidence.status='unknown'; evidence.fetched_at='2099-01-01'
        await session.commit()
        await apply_roster_status(session,packet,2,'c'*64)
        assert evidence.status=='unknown'


@pytest.mark.parametrize('code,label',[('source_http_403','HTTP 403'),('source_http_429','HTTP 429'),('ReadTimeout','не ответил вовремя')])
def test_failed_refresh_explains_source_and_preserves_saved_text(code,label):
    from bot.services.screen_data_status import note_read,screen_reads,append_data_status
    token=screen_reads.set(())
    try:
        note_read(stale=True,refresh_state='backoff',error_code=code)
        text=append_data_status('BOS 113 VS CLE 124')
        assert text == 'BOS 113 VS CLE 124'
        assert screen_reads.get()[-1][6] == code
    finally:
        screen_reads.reset(token)


def test_retirement_event_outranks_later_stale_roster_and_import_is_repeatable(tmp_path):
    import sqlite3,json
    from scripts.import_player_status_evidence import apply
    database=tmp_path/'catalogue.sqlite';source=tmp_path/'event.json'
    with sqlite3.connect(database) as db:
        db.execute('CREATE TABLE players(id INTEGER PRIMARY KEY,full_name TEXT,is_active INTEGER)')
        db.execute('INSERT INTO players VALUES(123,"Test Veteran",1)')
        db.execute('INSERT INTO players VALUES(124,"Historical NBA",0)')
        db.execute('CREATE TABLE player_status_evidence(player_id INTEGER PRIMARY KEY,status TEXT,effective_at TEXT,source_url TEXT,source_sha256 TEXT,fetched_at TEXT)')
        db.execute('INSERT INTO player_status_evidence VALUES(123,"active","2026-10-09","https://www.nba.com/players","aaa","2026-10-09")')
        db.execute('INSERT INTO player_status_evidence VALUES(124,"historical","2026-06-30","https://www.basketball-reference.com/","bbb","2026-10-09")')
    source.write_text(json.dumps({'events':[{'player_id':123,'player_name':'Test Veteran','status':'retired',
        'effective_at':'2026-02-13','source_url':'https://www.nba.com/news/test'}]}))
    apply(database,source);apply(database,source)
    with sqlite3.connect(database) as db:
        assert db.execute('SELECT status FROM player_status_evidence WHERE player_id=123').fetchone()==('retired',)
        assert db.execute('SELECT is_active FROM players ORDER BY id').fetchall()==[(0,),(0,)]
        assert db.execute('SELECT count(*) FROM player_status_evidence').fetchone()==(2,)
