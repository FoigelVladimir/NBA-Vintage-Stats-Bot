from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.config import config
from bot.database.native_reads import shutdown_native_reads
from bot.database.read_session import ShortReadSession
from bot.schemas.stats import PlayerBioDTO
from bot.services.base_stats_provider import BaseStatsProvider
from bot.services.local_stats_provider import LocalStatsProvider


@pytest.mark.asyncio
@pytest.mark.parametrize('workers', [0, 1])
async def test_compact_header_keeps_all_statuses_without_full_bio_or_stale_cache(tmp_path, monkeypatch, workers):
    monkeypatch.setattr(config, 'native_read_workers', workers)
    engine = create_async_engine('sqlite+aiosqlite:///' + (tmp_path / 'header.sqlite').as_posix())
    try:
        async with engine.begin() as connection:
            await connection.execute(text('CREATE TABLE players (id INTEGER PRIMARY KEY, full_name TEXT, is_active BOOLEAN)'))
            await connection.execute(text('CREATE TABLE player_status_evidence '
                '(player_id INTEGER PRIMARY KEY,status TEXT,source_url TEXT,effective_at TEXT)'))
            statuses = [('active', True), ('free_agent', True), ('retired', False),
                        ('historical', False), ('never_played_nba', False), ('unknown', None)]
            for number, (status, _) in enumerate(statuses, 1):
                await connection.execute(text('INSERT INTO players VALUES (:id,:name,1)'),
                                         {'id': number, 'name': f'Identity {number}'})
                await connection.execute(text('INSERT INTO player_status_evidence VALUES (:id,:status,:source,:date)'),
                    {'id': number, 'status': status, 'source': 'https://example.com/official', 'date': '2026-10-17'})
            await connection.execute(text("INSERT INTO players VALUES (7,'No evidence',NULL)"))
        provider = LocalStatsProvider(session_factory=async_sessionmaker(engine, class_=ShortReadSession))
        bio = AsyncMock(side_effect=AssertionError('Compact headers must not load a full biography'))
        monkeypatch.setattr(provider, 'get_player_bio', bio)
        for number, (status, active) in enumerate(statuses, 1):
            result = await provider.get_player_header(number)
            assert result.name == f'Identity {number}' and result.player_id == number
            assert result.is_active is active and result.nba_status == status
            assert result.status_source == 'https://example.com/official'
            assert result.status_effective_at == '2026-10-17'
        assert (await provider.get_player_header(7)).is_active is None
        async with engine.begin() as connection:
            await connection.execute(text("UPDATE player_status_evidence SET status='retired' WHERE player_id=1"))
        assert (await provider.get_player_header(1)).is_active is False
        bio.assert_not_awaited()
        # A missing catalogue identity retains the provider's existing fallback,
        # including historical identities not represented by a current NBA ID.
        bio.side_effect = None
        bio.return_value = PlayerBioDTO(player_id=-42, name='Historical identity', photo_url='', is_active=False)
        result = await provider.get_player_header(-42)
        assert result.name == 'Historical identity' and result.is_active is False
        bio.assert_awaited_once_with(-42)
    finally:
        await shutdown_native_reads(engine)
        await engine.dispose()


@pytest.mark.asyncio
async def test_compatibility_header_preserves_bio_provenance():
    class Provider:
        get_player_bio = AsyncMock(return_value=PlayerBioDTO(
            player_id=7, name='Verified Name', photo_url='', is_active=False,
            nba_status='retired', status_source='https://example.com/event', status_effective_at='2026-10-01'))
    result = await BaseStatsProvider.get_player_header(Provider(), 7)
    assert result.name == 'Verified Name' and result.nba_status == 'retired'
    assert result.status_source == 'https://example.com/event'
    assert result.status_effective_at == '2026-10-01'
