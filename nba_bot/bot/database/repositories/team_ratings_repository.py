"""Repository for interacting with persisted NBA team ratings and advanced metrics in SQLite."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional, Union
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import TeamRating
from bot.database.repositories.base import BaseRepository
from bot.schemas.team import TeamAdvancedStatsDTO

logger = logging.getLogger(__name__)


class TeamRatingsRepository(BaseRepository[TeamRating]):
    """Repository handling database operations for team ratings and advanced metrics."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(TeamRating, session)

    async def get_by_season(self, season: str) -> list[TeamAdvancedStatsDTO]:
        """Fetch all team ratings for a specific season from SQLite."""
        stmt = (
            select(TeamRating)
            .where(TeamRating.season == season)
            .order_by(TeamRating.ortg_rank.asc())
        )
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        if not rows:
            return []

        return [
            TeamAdvancedStatsDTO(
                team_id=r.team_id,
                team_name=r.team_name,
                team_abbreviation=r.team_abbreviation,
                pace=r.pace,
                ortg=r.ortg,
                drtg=r.drtg,
                net_rating=r.net_rating,
                pace_rank=r.pace_rank,
                ortg_rank=r.ortg_rank,
                drtg_rank=r.drtg_rank,
                pts_per_game=r.pts_per_game,
                opp_pts_per_game=r.opp_pts_per_game,
                is_preseason_empty=r.is_preseason_empty,
                season=r.season,
            )
            for r in rows
        ]

    async def get_last_updated(self, season: str) -> Optional[datetime]:
        """Get the latest update timestamp for team ratings of a given season."""
        stmt = (
            select(TeamRating.updated_at)
            .where(TeamRating.season == season)
            .order_by(TeamRating.updated_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def save_ratings(
        self,
        ratings: Union[list[TeamAdvancedStatsDTO], str],
        season: Optional[Union[str, list[TeamAdvancedStatsDTO]]] = None,
    ) -> int:
        """Atomically persist or replace team ratings for a specific season in SQLite."""
        if isinstance(ratings, str):
            actual_season = ratings
            actual_ratings = season if isinstance(season, list) else []
        else:
            actual_ratings = ratings if isinstance(ratings, list) else []
            actual_season = season if isinstance(season, str) else (
                actual_ratings[0].season if actual_ratings and actual_ratings[0].season else "2026-27"
            )

        if not actual_ratings:
            return 0

        # Replace existing season ratings atomically within transaction
        await self.session.execute(delete(TeamRating).where(TeamRating.season == actual_season))

        now_utc = datetime.now(timezone.utc)
        entities = [
            TeamRating(
                season=actual_season,
                team_id=r.team_id,
                team_name=r.team_name,
                team_abbreviation=r.team_abbreviation or r.abbreviation or "NBA",
                pace=float(r.pace or 99.5),
                ortg=float(r.ortg or 114.0),
                drtg=float(r.drtg or 112.0),
                net_rating=float(r.net_rating or 2.0),
                pace_rank=int(r.pace_rank or 15),
                ortg_rank=int(r.ortg_rank or 15),
                drtg_rank=int(r.drtg_rank or 15),
                pts_per_game=float(r.pts_per_game or 112.5),
                opp_pts_per_game=float(r.opp_pts_per_game or 110.2),
                is_preseason_empty=bool(r.is_preseason_empty),
                updated_at=now_utc,
            )
            for r in ratings
        ]
        self.session.add_all(entities)
        await self.session.commit()
        return len(entities)
