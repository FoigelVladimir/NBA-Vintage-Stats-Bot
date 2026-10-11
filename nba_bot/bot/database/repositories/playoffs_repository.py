"""Playoffs repository for interacting with historical NBA playoff series data."""
from typing import Any, Sequence
from sqlalchemy import select, delete
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalPlayoffSeries
from bot.database.repositories.base import BaseRepository


class PlayoffsRepository(BaseRepository[HistoricalPlayoffSeries]):
    """Repository handling database operations for historical NBA playoff series."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalPlayoffSeries, session)

    async def get_by_season(self, season: str) -> Sequence[HistoricalPlayoffSeries]:
        """Fetch all playoff series for a given season ordered by round_order and id."""
        stmt = (
            select(HistoricalPlayoffSeries)
            .where(HistoricalPlayoffSeries.season == season)
            .order_by(HistoricalPlayoffSeries.round_order.asc(), HistoricalPlayoffSeries.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()


    async def bulk_upsert(self, series_data: list[dict[str, Any]]) -> int:
        """Insert or update historical playoff series with idempotency."""
        if not series_data:
            return 0

        statements = []

        seasons_to_replace = {s["season"] for s in series_data if "season" in s}
        if seasons_to_replace:
            statements.append(
                delete(HistoricalPlayoffSeries).where(HistoricalPlayoffSeries.season.in_(seasons_to_replace))
            )

        chunk_size = 500
        for i in range(0, len(series_data), chunk_size):
            chunk = series_data[i : i + chunk_size]
            statements.append(insert(HistoricalPlayoffSeries).values(chunk))
        await self._execute_write(statements)
        return len(series_data)
