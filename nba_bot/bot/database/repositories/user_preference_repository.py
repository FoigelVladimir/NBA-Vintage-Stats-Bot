"""Repository for managing user preferences and favorite teams with L1 cache.

Write path
----------
All mutations (set_favorite_team, remove_favorite_team, set_tz_offset) are
routed through ``db_writer`` — the singleton AsyncDatabaseWriter that owns the
dedicated SQLite write session.  The caller can choose between fire-and-forget
(``wait=False``, default) and awaitable mode (``wait=True``).

Read path
---------
Reads always hit the L1 in-memory cache first; only on a miss does the
repository query the shared read session (``self.session``).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import ClassVar, Optional

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import UserPreference
from bot.database.write_operations import write_transaction
from bot.schemas.user_preference import UserPreferenceDTO


class UserPreferenceRepository:
    """Async repository for UserPreference persistence and fast in-memory caching.

    Architecture
    ~~~~~~~~~~~~
    * **L1 cache** — class-level ``dict[user_id, UserPreferenceDTO]``.
      Populated on first DB fetch and on every successful write.
    * **Read session** — ``self.session`` (shared read pool via middleware).
    * **Write session** — global ``db_writer`` singleton (single writer queue).
    """

    _cache: ClassVar[dict[int, UserPreferenceDTO]] = {}
    _cache_generation: ClassVar[int] = 0

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------

    @classmethod
    def clear_cache(cls) -> None:
        """Clear L1 in-memory cache (primarily for test isolation)."""
        cls._cache.clear()
        cls._cache_generation += 1

    @classmethod
    def _update_cache(cls, model: UserPreference, *, generation: int | None = None) -> UserPreferenceDTO:
        """Build a DTO from *model* and store it in L1 cache."""
        dto = UserPreferenceDTO(
            user_id=model.user_id,
            favorite_team_id=model.favorite_team_id,
            tz_offset_hours=model.tz_offset_hours,
            updated_at=model.updated_at,
        )
        if generation is not None and generation != cls._cache_generation:
            return cls._cache.get(model.user_id, dto)
        cls._cache[model.user_id] = dto
        return dto

    @classmethod
    def _store_write(cls, dto: UserPreferenceDTO) -> None:
        # A bounded global generation fences pending reads without retaining IDs.
        cls._cache_generation += 1
        cls._cache[dto.user_id] = dto

    @classmethod
    def _discard_write(cls, user_id: int, dto: UserPreferenceDTO) -> None:
        if cls._cache.get(user_id) is dto:
            cls._cache_generation += 1
            cls._cache.pop(user_id, None)

    # ------------------------------------------------------------------
    # Read path
    # ------------------------------------------------------------------

    async def get_user_preference(self, user_id: int) -> Optional[UserPreferenceDTO]:
        """Fetch user preferences, utilizing L1 cache when available.

        Returns cached DTO immediately on hit; falls back to DB read on miss.
        """
        if user_id in self._cache:
            return self._cache[user_id]

        generation = self._cache_generation
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if model is None:
            return self._cache.get(user_id)

        return self._update_cache(model, generation=generation)

    # ------------------------------------------------------------------
    # Write path — all mutations go through db_writer
    # ------------------------------------------------------------------

    async def _execute_write(self, write_cb, *, wait: bool = True) -> None:
        """Route write through db_writer if active, otherwise commit directly via self.session."""
        await write_transaction(self.session, write_cb, wait=wait)

    async def set_favorite_team(
        self,
        user_id: int,
        team_id: int,
        *,
        wait: bool = True,
    ) -> UserPreferenceDTO:
        """Set or update favorite team for a user.

        The DB write is serialised through ``db_writer`` (single-writer queue) when active.
        The L1 cache is updated *optimistically* before the write completes so
        that subsequent reads in the same request see the new value immediately.

        Parameters
        ----------
        user_id:
            Telegram user identifier.
        team_id:
            NBA team identifier.
        wait:
            ``True`` (default) — suspend until the write is committed.
            ``False`` — fire-and-forget; returns an optimistic DTO instantly.
        """
        now = datetime.now(timezone.utc)

        # Optimistic cache update (visible to same-request reads immediately)
        existing = await self.get_user_preference(user_id)
        optimistic_dto = UserPreferenceDTO(
            user_id=user_id,
            favorite_team_id=team_id,
            tz_offset_hours=existing.tz_offset_hours if existing else 3,
            updated_at=now,
        )
        self._store_write(optimistic_dto)

        async def _write(session) -> None:
            stmt = sqlite_insert(UserPreference).values(
                user_id=user_id,
                favorite_team_id=team_id,
                tz_offset_hours=optimistic_dto.tz_offset_hours,
                updated_at=now,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[UserPreference.user_id],
                set_={
                    "favorite_team_id": stmt.excluded.favorite_team_id,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await session.execute(stmt)

        try:
            await self._execute_write(_write, wait=wait)
        except BaseException:
            self._discard_write(user_id, optimistic_dto)
            raise
        return optimistic_dto

    async def remove_favorite_team(
        self,
        user_id: int,
        *,
        wait: bool = True,
    ) -> Optional[UserPreferenceDTO]:
        """Remove favorite team for a user.

        Returns ``None`` if the user has no stored preference.
        """
        existing = await self.get_user_preference(user_id)
        if existing is None:
            return None

        now = datetime.now(timezone.utc)
        updated_dto = UserPreferenceDTO(
            user_id=user_id,
            favorite_team_id=None,
            tz_offset_hours=existing.tz_offset_hours,
            updated_at=now,
        )
        self._store_write(updated_dto)

        async def _write(session) -> None:
            stmt = sqlite_insert(UserPreference).values(
                user_id=user_id,
                favorite_team_id=None,
                tz_offset_hours=updated_dto.tz_offset_hours,
                updated_at=now,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[UserPreference.user_id],
                set_={
                    "favorite_team_id": stmt.excluded.favorite_team_id,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await session.execute(stmt)

        try:
            await self._execute_write(_write, wait=wait)
        except BaseException:
            self._discard_write(user_id, updated_dto)
            raise
        return updated_dto

    async def set_tz_offset(
        self,
        user_id: int,
        tz_offset_hours: int,
        *,
        wait: bool = True,
    ) -> UserPreferenceDTO:
        """Set custom timezone offset (hours relative to UTC)."""
        now = datetime.now(timezone.utc)
        existing = await self.get_user_preference(user_id)
        updated_dto = UserPreferenceDTO(
            user_id=user_id,
            favorite_team_id=existing.favorite_team_id if existing else None,
            tz_offset_hours=tz_offset_hours,
            updated_at=now,
        )
        self._store_write(updated_dto)

        async def _write(session) -> None:
            stmt = sqlite_insert(UserPreference).values(
                user_id=user_id,
                favorite_team_id=updated_dto.favorite_team_id,
                tz_offset_hours=tz_offset_hours,
                updated_at=now,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[UserPreference.user_id],
                set_={
                    "tz_offset_hours": stmt.excluded.tz_offset_hours,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await session.execute(stmt)

        try:
            await self._execute_write(_write, wait=wait)
        except BaseException:
            self._discard_write(user_id, updated_dto)
            raise
        return updated_dto

