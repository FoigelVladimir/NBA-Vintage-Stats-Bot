"""Draft repository for interacting with historical NBA Draft picks data."""
from typing import Any, Sequence
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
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
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        seen = set()
        deduped = []
        for r in rows:
            if r.overall_pick not in seen:
                seen.add(r.overall_pick)
                deduped.append(r)
        return deduped

    async def get_by_year(self, draft_year: int) -> Sequence[HistoricalDraftPick]:
        """Fetch all draft picks for a given draft year ordered by overall pick."""
        stmt = (
            select(HistoricalDraftPick)
            .where(HistoricalDraftPick.draft_year == draft_year)
            .order_by(HistoricalDraftPick.overall_pick)
        )
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        seen = set()
        deduped = []
        for r in rows:
            if r.overall_pick not in seen:
                seen.add(r.overall_pick)
                deduped.append(r)
        return deduped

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
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        seen = set()
        deduped = []
        for r in rows:
            if r.overall_pick not in seen:
                seen.add(r.overall_pick)
                deduped.append(r)
        return deduped

    async def bulk_upsert(self, picks_data: list[dict[str, Any]]) -> int:
        """Insert or update historical draft picks with idempotency."""
        if not picks_data:
            return 0

        from sqlalchemy import delete
        seasons_to_replace = {p["season"] for p in picks_data if "season" in p}
        if seasons_to_replace:
            await self.session.execute(
                delete(HistoricalDraftPick).where(HistoricalDraftPick.season.in_(seasons_to_replace))
            )

        chunk_size = 500
        for i in range(0, len(picks_data), chunk_size):
            chunk = picks_data[i : i + chunk_size]
            await self.session.execute(insert(HistoricalDraftPick).values(chunk))
        await self.session.commit()
        return len(picks_data)
