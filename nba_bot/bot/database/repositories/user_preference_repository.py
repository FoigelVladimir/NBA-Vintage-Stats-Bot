"""Repository for managing user preferences and favorite teams with L1 cache."""
from datetime import datetime, timezone
from typing import ClassVar, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import UserPreference
from bot.schemas.user_preference import UserPreferenceDTO


class UserPreferenceRepository:
    """Async repository for UserPreference persistence and fast in-memory caching."""

    _cache: ClassVar[dict[int, UserPreferenceDTO]] = {}

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @classmethod
    def clear_cache(cls) -> None:
        """Clear L1 in-memory cache (primarily for test isolation)."""
        cls._cache.clear()

    async def get_user_preference(self, user_id: int) -> Optional[UserPreferenceDTO]:
        """Fetch user preferences, utilizing L1 cache when available."""
        if user_id in self._cache:
            return self._cache[user_id]

        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        dto = UserPreferenceDTO(
            user_id=model.user_id,
            favorite_team_id=model.favorite_team_id,
            tz_offset_hours=model.tz_offset_hours,
            updated_at=model.updated_at,
        )
        self._cache[user_id] = dto
        return dto

    async def set_favorite_team(self, user_id: int, team_id: int) -> UserPreferenceDTO:
        """Set or update favorite team for a user."""
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if not model:
            model = UserPreference(
                user_id=user_id,
                favorite_team_id=team_id,
                tz_offset_hours=3,
                updated_at=now,
            )
            self.session.add(model)
        else:
            model.favorite_team_id = team_id
            model.updated_at = now

        await self.session.commit()
        await self.session.refresh(model)

        dto = UserPreferenceDTO(
            user_id=model.user_id,
            favorite_team_id=model.favorite_team_id,
            tz_offset_hours=model.tz_offset_hours,
            updated_at=model.updated_at,
        )
        self._cache[user_id] = dto
        return dto

    async def remove_favorite_team(self, user_id: int) -> Optional[UserPreferenceDTO]:
        """Remove favorite team for a user."""
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        if not model:
            return None

        now = datetime.now(timezone.utc)
        model.favorite_team_id = None
        model.updated_at = now

        await self.session.commit()
        await self.session.refresh(model)

        dto = UserPreferenceDTO(
            user_id=model.user_id,
            favorite_team_id=None,
            tz_offset_hours=model.tz_offset_hours,
            updated_at=model.updated_at,
        )
        self._cache[user_id] = dto
        return dto

    async def set_tz_offset(self, user_id: int, tz_offset_hours: int) -> UserPreferenceDTO:
        """Set custom timezone offset (hours relative to UTC)."""
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        result = await self.session.execute(stmt)
        model = result.scalar_one_or_none()

        now = datetime.now(timezone.utc)
        if not model:
            model = UserPreference(
                user_id=user_id,
                favorite_team_id=None,
                tz_offset_hours=tz_offset_hours,
                updated_at=now,
            )
            self.session.add(model)
        else:
            model.tz_offset_hours = tz_offset_hours
            model.updated_at = now

        await self.session.commit()
        await self.session.refresh(model)

        dto = UserPreferenceDTO(
            user_id=model.user_id,
            favorite_team_id=model.favorite_team_id,
            tz_offset_hours=model.tz_offset_hours,
            updated_at=model.updated_at,
        )
        self._cache[user_id] = dto
        return dto
