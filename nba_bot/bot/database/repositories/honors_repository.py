"""Honors repository for interacting with historical NBA award rosters (All-NBA, All-Defensive, All-Rookie)."""
from typing import Any, Sequence
from sqlalchemy import select, delete
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalHonorsRoster
from bot.database.repositories.base import BaseRepository


class HonorsRepository(BaseRepository[HistoricalHonorsRoster]):
    """Repository handling database operations for historical NBA honor rosters."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalHonorsRoster, session)

    async def get_by_award_and_season(self, award_type: str, season: str) -> Sequence[HistoricalHonorsRoster]:
        """Fetch honors roster for an award type and season ordered by team_num and id."""
        stmt = (
            select(HistoricalHonorsRoster)
            .where(
                HistoricalHonorsRoster.award_type == award_type,
                HistoricalHonorsRoster.season == season,
            )
            .order_by(HistoricalHonorsRoster.team_num.asc(), HistoricalHonorsRoster.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_season(self, season: str) -> Sequence[HistoricalHonorsRoster]:
        """Fetch all honors rosters for a given season."""
        stmt = (
            select(HistoricalHonorsRoster)
            .where(HistoricalHonorsRoster.season == season)
            .order_by(HistoricalHonorsRoster.award_type.asc(), HistoricalHonorsRoster.team_num.asc(), HistoricalHonorsRoster.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def bulk_upsert(self, honors_data: list[dict[str, Any]]) -> int:
        """Insert or update historical honors rosters with idempotency."""
        if not honors_data:
            return 0

        statements = []

        # Replace matching (season, award_type) pairs
        keys_to_replace = {(h["season"], h["award_type"]) for h in honors_data if "season" in h and "award_type" in h}
        for season, award_type in keys_to_replace:
            statements.append(
                delete(HistoricalHonorsRoster).where(
                    HistoricalHonorsRoster.season == season,
                    HistoricalHonorsRoster.award_type == award_type,
                )
            )

        chunk_size = 500
        for i in range(0, len(honors_data), chunk_size):
            chunk = honors_data[i : i + chunk_size]
            statements.append(insert(HistoricalHonorsRoster).values(chunk))
        await self._execute_write(statements)
        return len(honors_data)
