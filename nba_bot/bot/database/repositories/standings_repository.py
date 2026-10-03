"""Standings repository for interacting with historical NBA standings data."""
from typing import Any, Sequence
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalStanding
from bot.database.repositories.base import BaseRepository


class StandingsRepository(BaseRepository[HistoricalStanding]):
    """Repository handling database operations for historical NBA standings."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalStanding, session)

    async def get_by_season(self, season: str) -> Sequence[HistoricalStanding]:
        """Fetch all standings entries for a given season ordered by conference and rank."""
        stmt = (
            select(HistoricalStanding)
            .where(HistoricalStanding.season == season)
            .order_by(HistoricalStanding.conference, HistoricalStanding.rank)
        )
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        seen = set()
        deduped = []
        for r in rows:
            key = (r.conference, r.rank)
            if key not in seen:
                seen.add(key)
                deduped.append(r)
        return deduped

    async def get_by_season_and_conference(self, season: str, conference: str) -> Sequence[HistoricalStanding]:
        """Fetch standings entries for a specific season and conference ordered by rank."""
        stmt = (
            select(HistoricalStanding)
            .where(
                HistoricalStanding.season == season,
                HistoricalStanding.conference == conference,
            )
            .order_by(HistoricalStanding.rank.asc())
        )
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        seen = set()
        deduped = []
        for r in rows:
            if r.rank not in seen:
                seen.add(r.rank)
                deduped.append(r)
        return deduped

    async def bulk_upsert(self, standings_data: list[dict[str, Any]]) -> int:
        """Insert or update historical standings records with idempotency."""
        if not standings_data:
            return 0

        from sqlalchemy import delete
        seasons_to_replace = {s["season"] for s in standings_data if "season" in s}
        if seasons_to_replace:
            await self.session.execute(
                delete(HistoricalStanding).where(HistoricalStanding.season.in_(seasons_to_replace))
            )

        chunk_size = 500
        for i in range(0, len(standings_data), chunk_size):
            chunk = standings_data[i : i + chunk_size]
            await self.session.execute(insert(HistoricalStanding).values(chunk))
        await self.session.commit()
        return len(standings_data)
