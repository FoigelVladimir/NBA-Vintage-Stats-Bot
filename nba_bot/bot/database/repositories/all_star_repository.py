"""All-Star repository for interacting with historical NBA All-Star game results and rosters."""
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalAllStarGame
from bot.database.repositories.base import BaseRepository


class AllStarRepository(BaseRepository[HistoricalAllStarGame]):
    """Repository handling database operations for historical NBA All-Star games."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalAllStarGame, session)

    async def get_game_by_season(self, season: str) -> Optional[HistoricalAllStarGame]:
        """Fetch All-Star game record for a given season."""
        stmt = (
            select(HistoricalAllStarGame)
            .where(HistoricalAllStarGame.season == season)
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()
