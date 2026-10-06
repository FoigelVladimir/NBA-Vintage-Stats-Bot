"""Repository for interacting with historical NBA championship rosters."""
from typing import Any, Sequence
from sqlalchemy import select, delete
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalChampionRoster
from bot.database.repositories.base import BaseRepository


class ChampionRosterRepository(BaseRepository[HistoricalChampionRoster]):
    """Repository handling database operations for historical NBA championship team rosters."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalChampionRoster, session)

    async def get_by_player_id(self, player_id: int) -> Sequence[HistoricalChampionRoster]:
        """Fetch all championship rosters containing the specified player."""
        stmt = (
            select(HistoricalChampionRoster)
            .where(HistoricalChampionRoster.player_id == player_id)
            .order_by(HistoricalChampionRoster.champion_year.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_championship_years(self, player_id: int) -> list[str]:
        """Retrieve distinct championship calendar years won by a player."""
        rosters = await self.get_by_player_id(player_id)
        return sorted(list({r.champion_year for r in rosters}))

    async def get_by_season(self, season: str) -> Sequence[HistoricalChampionRoster]:
        """Fetch the championship roster for a given season."""
        stmt = (
            select(HistoricalChampionRoster)
            .where(HistoricalChampionRoster.season == season)
            .order_by(HistoricalChampionRoster.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def bulk_upsert(self, roster_data: list[dict[str, Any]]) -> int:
        """Insert or replace historical champion rosters with idempotency."""
        if not roster_data:
            return 0

        statements = []

        seasons_to_replace = {r["season"] for r in roster_data if "season" in r}
        for season in seasons_to_replace:
            statements.append(
                delete(HistoricalChampionRoster).where(
                    HistoricalChampionRoster.season == season,
                )
            )

        chunk_size = 500
        for i in range(0, len(roster_data), chunk_size):
            chunk = roster_data[i : i + chunk_size]
            statements.append(insert(HistoricalChampionRoster).values(chunk))
        await self._execute_write(statements)
        return len(roster_data)
