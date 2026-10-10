"""Official events protect every player, not a hardcoded list of names."""
from datetime import datetime,timezone,timedelta
import pytest
from sqlalchemy import select,func
from bot.database.models import Player,PlayerStatusEvidence,SyncJob
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.sync import SyncRepository
from bot.services.local_stats_provider import request_key
from bot.schemas.sync import SnapshotInput
from tests.integration.test_primary_routing_contract import primary


@pytest.mark.asyncio
async def test_retirement_wins_over_stale_bio_and_bulk_catalogue(primary):
    maker,provider=primary
    async with maker() as session:
        session.add(Player(id=123,full_name='Test Veteran',first_name='Test',last_name='Veteran',is_active=False))
        session.add(PlayerStatusEvidence(player_id=123,status='retired',effective_at='2020-01-01',
            source_url='https://www.nba.com/news/test',source_sha256='a'*64,fetched_at='2026-10-09'))
        await session.commit()
        await SyncRepository(session).publish(SnapshotInput(data_key=request_key('get_player_bio',{'player_id':123}),
            kind='bio',payload={'value':{'player_id':123,'name':'Test Veteran','is_active':True,'photo_url':''}},
            source='NBA',source_version='1',source_family='nba',fetched_at=datetime.now(timezone.utc),
            fresh_until=datetime.now(timezone.utc)+timedelta(days=1)))
    assert (await provider.get_player_bio(123)).is_active is False
    async with maker() as session:
        await PlayerRepository(session).bulk_upsert([{'id':123,'full_name':'Test Veteran','first_name':'Test','last_name':'Veteran','is_active':True}])
        assert (await session.get(Player,123)).is_active is False
        assert await session.scalar(select(func.count()).select_from(SyncJob))==0


@pytest.mark.asyncio
async def test_unknown_internal_identity_never_enqueues(primary):
    maker,provider=primary
    async with maker() as session:
        session.add(Player(id=-123,full_name='Draft Prospect',first_name='Draft',last_name='Prospect',is_active=None))
        await session.commit()
    bio=await provider.get_player_bio(-123)
    assert bio.is_active is None and bio.photo_url==''
    await provider.refresh('get_player_bio',{'player_id':-123})
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(SyncJob))==0


@pytest.mark.parametrize('status',['active','free_agent'])
@pytest.mark.asyncio
async def test_confirmed_active_status_survives_stale_bulk_inactive(primary,status):
    maker,provider=primary
    async with maker() as session:
        session.add(Player(id=123,full_name='Test Current',first_name='Test',last_name='Current',is_active=True))
        session.add(PlayerStatusEvidence(player_id=123,status=status,effective_at='2026-10-09',
            source_url='https://www.nba.com/news/test',source_sha256='a'*64,fetched_at='2026-10-10'))
        await session.commit()
        await PlayerRepository(session).bulk_upsert([{'id':123,'full_name':'Test Current',
            'first_name':'Test','last_name':'Current','is_active':False}])
        assert (await session.get(Player,123)).is_active is True
    assert (await provider.get_player_bio(123)).nba_status==status
