"""Archive repository for interacting with historical season data."""
from typing import Any, Optional, Sequence
from sqlalchemy import desc, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import SeasonArchive
from bot.database.repositories.base import BaseRepository


class ArchiveRepository(BaseRepository[SeasonArchive]):
    """Repository handling database operations for historical NBA seasons."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(SeasonArchive, session)

    async def get_by_decade(self, decade: str) -> Sequence[SeasonArchive]:
        """Fetch all seasons belonging to a given decade, sorted descending by year.

        Args:
            decade: Decade label (e.g. '1990s', '2020s').

        Returns:
            Sequence of SeasonArchive records ordered descending.
        """
        stmt = (
            select(SeasonArchive)
            .where(SeasonArchive.decade == decade)
            .order_by(desc(SeasonArchive.season_id))
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_season(self, season_id: str) -> Optional[SeasonArchive]:
        """Fetch full details for a specific NBA season.

        Args:
            season_id: Season identifier (e.g. '1995-96', '2023-24').

        Returns:
            SeasonArchive record if found, None otherwise.
        """
        stmt = select(SeasonArchive).where(SeasonArchive.season_id == season_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def bulk_upsert(self, seasons_data: list[dict[str, Any]], *, preserve_existing: bool = False) -> int:
        """Insert or update historical season records using SQLite ON CONFLICT DO UPDATE.

        Args:
            seasons_data: List of dictionaries matching SeasonArchive columns.

        Returns:
            Number of seasons saved.
        """
        if not seasons_data:
            return 0

        stmt = insert(SeasonArchive).values(seasons_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SeasonArchive.season_id],
            set_={
                "decade": stmt.excluded.decade,
                "champion_name": stmt.excluded.champion_name,
                "champion_team_id": stmt.excluded.champion_team_id,
                "runner_up_name": stmt.excluded.runner_up_name,
                "finals_score": stmt.excluded.finals_score,
                "finals_mvp": stmt.excluded.finals_mvp,
                "season_mvp": stmt.excluded.season_mvp,
                "scoring_leader": stmt.excluded.scoring_leader,
            }
        )
        if preserve_existing:
            # Startup fills missing seasons without reverting reviewed/user values.
            stmt = insert(SeasonArchive).values(seasons_data).on_conflict_do_nothing(
                index_elements=[SeasonArchive.season_id])
        await self._execute_write([stmt])
        return len(seasons_data)
