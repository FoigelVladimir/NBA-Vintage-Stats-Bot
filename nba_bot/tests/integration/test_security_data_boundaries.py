"""Keep parameterized SQL, per-user preferences and snapshot ownership intact."""
from datetime import datetime, timezone
from sqlalchemy import func, select
from bot.database.models import Player, Team
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from tests.integration.test_local_stats_provider import maker


async def test_sql_payload_is_stored_and_queried_as_plain_text(test_session):
    payload = "x' OR 1=1; DROP TABLE players; --"
    test_session.add_all([Player(id=1, full_name='Ordinary', first_name='A', last_name='B'),
                          Player(id=2, full_name=payload, first_name='X', last_name='Y')])
    await test_session.commit()
    repo = PlayerRepository(test_session)
    assert (await repo.get_by_name(payload)).id == 2
    assert await repo.get_by_id('1 OR 1=1') is None
    assert await test_session.scalar(select(func.count(Player.id))) == 2


async def test_favorites_are_isolated_between_users(test_session):
    UserPreferenceRepository.clear_cache()
    test_session.add_all([Team(id=i, full_name=f'Team {i}', abbreviation=f'T{i}',
        conference='East', division='Atlantic') for i in (1, 2)])
    await test_session.commit()
    repo = UserPreferenceRepository(test_session)
    try:
        await repo.set_favorite_team(100, 1)
        await repo.set_favorite_team(200, 2)
        await repo.remove_favorite_team(100)
        assert (await repo.get_user_preference(100)).favorite_team_id is None
        assert (await repo.get_user_preference(200)).favorite_team_id == 2
    finally:
        UserPreferenceRepository.clear_cache()


async def test_foreign_snapshot_id_cannot_select_another_data_key(maker):
    snapshots = []
    async with maker() as session:
        repo = SyncRepository(session)
        for date in ('2026-10-05', '2026-10-06'):
            args = {'game_date': date}
            sid, _, _ = await repo.publish(SnapshotInput(data_key=request_key('get_scoreboard', args),
                kind='get_scoreboard', payload={'value': {'date_str': date, 'games': []}},
                source='fixture', source_family='test', source_version='1',
                fetched_at=datetime.now(timezone.utc)))
            snapshots.append(sid)
        assert await repo.latest(request_key('get_scoreboard', {'game_date': '2026-10-06'}), snapshots[0]) is None
    local = LocalStatsProvider(session_factory=maker)
    value = await local._read('get_scoreboard', {'game_date': '2026-10-06'}, snapshot_id=snapshots[0])
    assert value.date_str == '2026-10-06'
    value = await local._read('get_scoreboard', {'game_date': '2026-10-06'}, snapshot_id=0)
    assert value.date_str == '2026-10-06'
