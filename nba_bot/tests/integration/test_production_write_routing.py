"""Check the actual writer routing with separate connections to a disk SQLite DB."""
import asyncio
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from bot.database.base import Base
from bot.database.models import Player, Team, UserPreference
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.team_ratings_repository import TeamRatingsRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.database.writer import AsyncDatabaseWriter
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.nba_api_adapter import NBAApiAdapter


@pytest.mark.asyncio
async def test_mixed_repositories_use_one_writer_for_file_database(tmp_path, monkeypatch):
    from bot.database import session as database

    url = "sqlite+aiosqlite:///" + (tmp_path / "concurrent.db").as_posix()
    readers = create_async_engine(url)
    writes = create_async_engine(url, pool_size=1, max_overflow=0)
    async with readers.begin() as connection:
        await connection.exec_driver_sql("PRAGMA journal_mode=WAL")
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(readers, expire_on_commit=False, info={"use_database_writer": True})
    writer = AsyncDatabaseWriter(async_sessionmaker(writes, expire_on_commit=False), maxsize=5)
    monkeypatch.setattr(database, "engine", readers)
    monkeypatch.setattr(database, "db_writer", writer)
    monkeypatch.setattr(UserPreferenceRepository, "_cache", {})
    writer.start()

    async def write(index):
        async with factory() as session:
            # A direct reader-side commit would defeat single-writer routing.
            monkeypatch.setattr(session, "commit", AsyncMock(side_effect=AssertionError("Reader wrote to DB")))
            await PlayerRepository(session).bulk_upsert([dict(
                id=900000 + index, full_name=f"Player {index}", first_name="Player",
                last_name=str(index), is_active=True,
            )])
            await TeamRepository(session).bulk_upsert([dict(
                id=index, full_name=f"Team {index}", abbreviation="TST",
                conference="West", division="Test",
            )])
            await UserPreferenceRepository(session).set_favorite_team(index, index)

    try:
        await asyncio.wait_for(asyncio.gather(*(write(i) for i in range(1, 41))), timeout=30)
        async with factory() as session:
            assert len((await session.execute(select(Player))).scalars().all()) == 40
            assert len((await session.execute(select(Team))).scalars().all()) == 40
            assert len((await session.execute(select(UserPreference))).scalars().all()) == 40
    finally:
        await writer.stop()
        await readers.dispose()
        await writes.dispose()


@pytest.mark.asyncio
async def test_team_ratings_preserve_zero_values(test_session):
    repository = TeamRatingsRepository(test_session)
    rating = TeamAdvancedStatsDTO(
        team_id=1, team_name="Test", team_abbreviation="TST", season="2026-27",
        net_rating=0.0, pts_per_game=0.0, opp_pts_per_game=0.0,
        ortg=0.0, drtg=0.0, pace=0.0, pace_rank=0, ortg_rank=0, drtg_rank=0,
    )
    await repository.save_ratings([rating])
    stored = (await repository.get_by_season("2026-27"))[0]
    assert stored.net_rating == 0.0
    assert stored.ortg == 0.0
    await repository.bulk_upsert([rating.model_dump()])
    stored = (await repository.get_by_season("2026-27"))[0]
    assert stored.net_rating == 0.0


@pytest.mark.asyncio
async def test_preference_cache_preserves_other_fields_and_evicts_failed_write(test_session, monkeypatch):
    monkeypatch.setattr(UserPreferenceRepository, "_cache", {})
    repository = UserPreferenceRepository(test_session)
    await repository.set_favorite_team(87, 1)
    UserPreferenceRepository.clear_cache()
    dto = await repository.set_tz_offset(87, 6)
    assert dto.favorite_team_id == 1
    UserPreferenceRepository.clear_cache()
    dto = await repository.set_favorite_team(87, 2)
    assert dto.tz_offset_hours == 6
    monkeypatch.setattr(repository, "_execute_write", AsyncMock(side_effect=RuntimeError("Write failed")))
    with pytest.raises(RuntimeError, match="Write failed"):
        await repository.set_favorite_team(87, 3)
    assert 87 not in UserPreferenceRepository._cache
    assert (await repository.get_user_preference(87)).favorite_team_id == 2


@pytest.mark.asyncio
async def test_adapter_persists_fetched_career_into_configured_database(test_session, monkeypatch):
    await PlayerRepository(test_session).bulk_upsert([dict(
        id=88888, full_name="Player", first_name="Player", last_name="Test", is_active=True,
    )])

    @asynccontextmanager
    async def get_session():
        yield test_session

    monkeypatch.setattr(NBAApiAdapter, "_write_session", staticmethod(get_session))
    payload = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": [
        "GP", "PTS", "REB", "AST", "FG_PCT", "FG3_PCT", "FT_PCT",
    ], "rowSet": [[12, 30, 8, 5, .5, .25, .75]]}]}
    await NBAApiAdapter._upsert_player_career_to_local_db(88888, payload)
    test_session.expire_all()
    stored = await PlayerRepository(test_session).get_by_id(88888)
    assert stored.gp_career == 12
    assert stored.pts_career == 30
    assert stored.career_payload == payload


@pytest.mark.asyncio
@pytest.mark.parametrize("attempts, expected", [(2, 0.0), (0, None)])
async def test_career_write_distinguishes_missed_shots_and_missing_percentage(test_session, attempts, expected):
    await PlayerRepository(test_session).bulk_upsert([dict(
        id=88889, full_name="Player", first_name="Player", last_name="Test", is_active=True,
    )])
    payload = {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": [
        "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA",
    ], "rowSet": [[3, 0, 0, 1, 0, attempts, 0, attempts, 0, attempts]]}]}
    await NBAApiAdapter._upsert_player_career_to_local_db(88889, payload)
    test_session.expire_all()
    stored = await PlayerRepository(test_session).get_by_id(88889)
    assert stored.fg_pct == expected
    assert stored.fg3_pct == expected
    assert stored.ft_pct == expected
