"""Team repository for interacting with the teams table."""
from typing import Any, Optional, Sequence

from sqlalchemy import select, union
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Team
from bot.database.repositories.base import BaseRepository


class TeamRepository(BaseRepository[Team]):
    """Repository handling database operations for NBA teams."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Team, session)

    async def get_seasons(self, team_id: int) -> list[str]:
        """Return seasons backed by appearances or stored team ratings."""
        from bot.database.models import TeamRating, TeamSeasonAppearance
        query = union(
            select(TeamSeasonAppearance.season).where(TeamSeasonAppearance.team_id == team_id),
            select(TeamRating.season).where(TeamRating.team_id == team_id),
        ).order_by("season")
        return sorted(await self.session.scalars(query), reverse=True)

    async def get_by_abbreviation(self, abbreviation: str) -> Optional[Team]:
        """Fetch a team by its 3-letter abbreviation (e.g. 'LAL', 'BOS').

        Args:
            abbreviation: Upper-case team abbreviation.

        Returns:
            Team record if found, None otherwise.
        """
        stmt = select(Team).where(Team.abbreviation == abbreviation.upper())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_conference(self, conference: str) -> Sequence[Team]:
        """Fetch all teams in a given conference ('East' or 'West').

        Args:
            conference: Conference name.

        Returns:
            Sequence of Team records.
        """
        stmt = select(Team).where(Team.conference == conference)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def bulk_upsert(self, teams_data: list[dict[str, Any]]) -> int:
        """Insert or update team records using SQLite ON CONFLICT DO UPDATE.

        Args:
            teams_data: List of dictionaries matching Team columns.

        Returns:
            Number of teams saved.
        """
        if not teams_data:
            return 0

        stmt = insert(Team).values(teams_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Team.id],
            set_={
                "full_name": stmt.excluded.full_name,
                "abbreviation": stmt.excluded.abbreviation,
                "conference": stmt.excluded.conference,
                "division": stmt.excluded.division,
            }
        )
        await self._execute_write([stmt])
        return len(teams_data)
