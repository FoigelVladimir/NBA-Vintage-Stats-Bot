"""All-Star repository for interacting with historical NBA All-Star game results and rosters."""
from typing import Any, Optional, Sequence
from sqlalchemy import select, delete
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalAllStarGame, HistoricalAllStarRoster
from bot.database.repositories.base import BaseRepository


class AllStarRepository(BaseRepository[HistoricalAllStarGame]):
    """Repository handling database operations for historical NBA All-Star games and rosters."""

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

    async def get_roster_by_season(self, season: str) -> Sequence[HistoricalAllStarRoster]:
        """Fetch all roster members for All-Star game of a season."""
        stmt = (
            select(HistoricalAllStarRoster)
            .where(HistoricalAllStarRoster.season == season)
            .order_by(HistoricalAllStarRoster.team_name.asc(), HistoricalAllStarRoster.is_starter.desc(), HistoricalAllStarRoster.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def bulk_upsert_games(self, games_data: list[dict[str, Any]]) -> int:
        """Insert or update historical All-Star games with idempotency."""
        if not games_data:
            return 0

        statements = []

        seasons_to_replace = {g["season"] for g in games_data if "season" in g}
        if seasons_to_replace:
            statements.append(
                delete(HistoricalAllStarGame).where(HistoricalAllStarGame.season.in_(seasons_to_replace))
            )

        chunk_size = 500
        for i in range(0, len(games_data), chunk_size):
            chunk = games_data[i : i + chunk_size]
            statements.append(insert(HistoricalAllStarGame).values(chunk))
        await self._execute_write(statements)
        return len(games_data)

    async def bulk_upsert_rosters(self, rosters_data: list[dict[str, Any]]) -> int:
        """Insert or update historical All-Star rosters with idempotency."""
        if not rosters_data:
            return 0

        statements = []

        seasons_to_replace = {r["season"] for r in rosters_data if "season" in r}
        if seasons_to_replace:
            statements.append(
                delete(HistoricalAllStarRoster).where(HistoricalAllStarRoster.season.in_(seasons_to_replace))
            )

        chunk_size = 500
        for i in range(0, len(rosters_data), chunk_size):
            chunk = rosters_data[i : i + chunk_size]
            statements.append(insert(HistoricalAllStarRoster).values(chunk))
        await self._execute_write(statements)
        return len(rosters_data)
