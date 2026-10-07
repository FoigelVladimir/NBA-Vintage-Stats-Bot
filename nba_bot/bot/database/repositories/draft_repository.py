"""Draft repository for interacting with historical NBA Draft picks data."""
from typing import Any, Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalDraftPick
from bot.database.repositories.base import BaseRepository


class DraftRepository(BaseRepository[HistoricalDraftPick]):
    """Repository handling database operations for historical NBA drafts."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalDraftPick, session)

    async def get_by_season(self, season: str) -> Sequence[HistoricalDraftPick]:
        """Fetch all draft picks for a given season ordered by overall pick."""
        stmt = (
            select(HistoricalDraftPick)
            .where(HistoricalDraftPick.season == season)
            .order_by(HistoricalDraftPick.overall_pick)
        )
        return await self._ordered_unique(stmt, "overall_pick")

    async def get_by_year(self, draft_year: int) -> Sequence[HistoricalDraftPick]:
        """Fetch all draft picks for a given draft year ordered by overall pick."""
        stmt = (
            select(HistoricalDraftPick)
            .where(HistoricalDraftPick.draft_year == draft_year)
            .order_by(HistoricalDraftPick.overall_pick)
        )
        return await self._ordered_unique(stmt, "overall_pick")

    async def get_by_year_and_round(self, draft_year: int, round_num: int) -> Sequence[HistoricalDraftPick]:
        """Fetch draft picks for target calendar year and round strictly ordered by overall pick."""
        stmt = (
            select(HistoricalDraftPick)
            .where(
                HistoricalDraftPick.draft_year == draft_year,
                HistoricalDraftPick.round_num == round_num,
            )
            .order_by(HistoricalDraftPick.overall_pick.asc())
        )
        return await self._ordered_unique(stmt, "overall_pick")

    async def get_by_player(self, player_id: int):
        return await self.session.scalar(select(self.model).where(self.model.player_id == player_id)
                                         .order_by(self.model.draft_year).limit(1))

    async def bulk_upsert(self, picks_data: list[dict[str, Any]]) -> int:
        """Insert or update historical draft picks with idempotency."""
        return await self._replace_seasons(picks_data)
