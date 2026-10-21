"""Regression of a real SQLite stale-read/commit race found on VPS."""

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome", ["commit", "rollback", "cancel", "clear", "other_user"]
)
async def test_old_preference_read_does_not_replace_a_new_committed_setting(
    tmp_path, outcome
):
    from bot.database.models import Team, UserPreference
    from bot.database.repositories.user_preference_repository import (
        UserPreferenceRepository as Repo,
    )

    path = tmp_path / "preferences.sqlite"
    engine = create_async_engine("sqlite+aiosqlite:///" + path.as_posix())
    maker = async_sessionmaker(engine, expire_on_commit=False)
    Repo.clear_cache()
    release = asyncio.Event()
    fetched = asyncio.Event()
    old_task = None
    try:
        async with engine.begin() as conn:
            await conn.exec_driver_sql("PRAGMA journal_mode=WAL")
            await conn.run_sync(lambda c: Team.__table__.create(c))
            await conn.run_sync(lambda c: UserPreference.__table__.create(c))
            await conn.execute(
                UserPreference.__table__.insert().values(
                    user_id=91001,
                    tz_offset_hours=3,
                    updated_at=datetime.now(timezone.utc),
                )
            )
        async with maker() as reader, maker() as writer:

            class PausedResult:
                async def execute(self, *args, **kwargs):
                    result = await reader.execute(*args, **kwargs)
                    fetched.set()
                    await release.wait()
                    return result

            old_task = asyncio.create_task(
                Repo(PausedResult()).get_user_preference(91001)
            )
            await asyncio.wait_for(fetched.wait(), 3)
            if outcome == "commit":
                updated = await Repo(writer).set_tz_offset(91001, 7)
                assert updated.tz_offset_hours == 7
            elif outcome in ("rollback", "cancel"):
                repository = Repo(writer)
                failure = (
                    RuntimeError if outcome == "rollback" else asyncio.CancelledError
                )
                repository._execute_write = AsyncMock(side_effect=failure)
                with pytest.raises(failure):
                    await repository.set_tz_offset(91001, 7)
            elif outcome == "clear":
                Repo.clear_cache()
            else:
                await Repo(writer).set_tz_offset(91002, 7)
            release.set()
            await old_task
            async with maker() as check:
                stored = (
                    await check.execute(
                        select(UserPreference.tz_offset_hours).where(
                            UserPreference.user_id == 91001
                        )
                    )
                ).scalar_one()
            assert stored == (7 if outcome == "commit" else 3)
            if outcome == "commit":
                assert Repo._cache[91001].tz_offset_hours == stored, (
                    "A late old read replaced a newer committed preference in L1 cache"
                )
            else:
                assert 91001 not in Repo._cache
            if outcome == "other_user":
                assert Repo._cache[91002].tz_offset_hours == 7
    finally:
        release.set()
        if old_task is not None:
            await asyncio.gather(old_task, return_exceptions=True)
        Repo.clear_cache()
        await engine.dispose()
