"""Archive repository for interacting with historical season data."""
from typing import Any, Optional, Sequence
from sqlalchemy import desc, select, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import SeasonArchive
from bot.database.repositories.base import BaseRepository
from bot.database.shared_repository_reads import share_repository_read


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
        decades = ('1940s', '1950s') if decade == '1950s & 40s' else (decade,)
        stmt = (
            select(SeasonArchive)
            .where(SeasonArchive.decade.in_(decades))
            .order_by(desc(SeasonArchive.season_id))
        )
        result = await self.session.execute(stmt)
        stored = {row.season_id: row for row in result.scalars().all()}
        for season_id in await self._covered_seasons():
            if self._decade(season_id) in decades and season_id not in stored:
                stored[season_id] = self._empty_card(season_id)
        return [await self._with_official_final(row) for row in sorted(stored.values(), key=lambda row: row.season_id, reverse=True)]

    async def _with_official_final(self,row):
        tables=set((await self.session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))).scalars())
        if 'archive_official_finals' not in tables or 'archive_official_finals_resolution' not in tables:
            return row
        final=(await self.session.execute(text("SELECT f.*,COALESCE(r.score,f.score) AS accepted_score FROM archive_official_finals f LEFT JOIN archive_official_finals_resolution r USING(season) WHERE f.season=:season AND (f.status='accepted' OR r.season IS NOT NULL)"),dict(season=row.season_id))).mappings().first()
        if not final:
            return row
        values={column.name:getattr(row,column.name) for column in SeasonArchive.__table__.columns}
        values.update(champion_name=final['champion_name'],runner_up_name=final['runner_up_name'],
                      champion_team_id=final['champion_team_id'],finals_score=final['accepted_score'])
        return SeasonArchive(**values)

    @staticmethod
    def _decade(season_id):
        return f"{int(season_id[:4]) // 10 * 10}s"

    @classmethod
    def _empty_card(cls, season_id):
        return SeasonArchive(season_id=season_id, decade=cls._decade(season_id),
                             champion_name="", runner_up_name="", finals_score="")

    async def _covered_seasons(self):
        tables = set((await self.session.execute(text(
            "SELECT name FROM sqlite_master WHERE type='table'"))).scalars())
        periods = set()
        if "candidate_player_season_stats" in tables:
            years = (await self.session.execute(text(
                "SELECT DISTINCT season_end_year FROM candidate_player_season_stats "
                "WHERE league IN ('NBA','BAA')"))).scalars()
            periods.update(f"{year-1}-{year%100:02d}" for year in years)
        if "candidate_draft_pick" in tables:
            years = (await self.session.execute(text(
                "SELECT DISTINCT season_end_year FROM candidate_draft_pick "
                "WHERE league IN ('NBA','BAA')"))).scalars()
            periods.update(f"{year}-{(year+1)%100:02d}" for year in years)
        return periods

    @share_repository_read
    async def get_season(self, season_id: str) -> Optional[SeasonArchive]:
        """Fetch full details for a specific NBA season.

        Args:
            season_id: Season identifier (e.g. '1995-96', '2023-24').

        Returns:
            SeasonArchive record if found, None otherwise.
        """
        stmt = select(SeasonArchive).where(SeasonArchive.season_id == season_id)
        result = await self.session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is not None:
            return await self._with_official_final(row)
        return self._empty_card(season_id) if season_id in await self._covered_seasons() else None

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
