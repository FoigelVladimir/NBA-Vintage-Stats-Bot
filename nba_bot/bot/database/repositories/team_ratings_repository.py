"""Repository for interacting with persisted NBA team ratings and advanced metrics in SQLite."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Optional, Union

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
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

    async def latest_before(self, season: str) -> str | None:
        return await self.session.scalar(select(TeamRating.season).where(
            TeamRating.season < season).order_by(TeamRating.season.desc()).limit(1))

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
        now_utc = datetime.now(timezone.utc)
        records = [
            dict(
                season=actual_season,
                team_id=r.team_id,
                team_name=r.team_name,
                team_abbreviation=r.team_abbreviation or r.abbreviation or "NBA",
                pace=r.pace,
                ortg=r.ortg,
                drtg=r.drtg,
                net_rating=r.net_rating,
                pace_rank=r.pace_rank,
                ortg_rank=r.ortg_rank,
                drtg_rank=r.drtg_rank,
                pts_per_game=r.pts_per_game,
                opp_pts_per_game=r.opp_pts_per_game,
                is_preseason_empty=bool(r.is_preseason_empty),
                updated_at=now_utc,
            )
            for r in actual_ratings
        ]
        await self._execute_write([
            delete(TeamRating).where(TeamRating.season == actual_season),
            sqlite_insert(TeamRating).values(records),
        ])
        return len(records)

    async def bulk_upsert(self, ratings_data: list[dict[str, Any]]) -> int:
        """Insert or update team ratings records idempotently in bulk."""
        if not ratings_data:
            return 0

        now_utc = datetime.now(timezone.utc)
        normalized = []
        for r in ratings_data:
            normalized.append({
                "season": str(r["season"]),
                "team_id": int(r["team_id"]),
                "team_name": str(r["team_name"]),
                "team_abbreviation": str(r.get("team_abbreviation") or r.get("team_tri") or "NBA"),
                "pace": float(r["pace"]) if r.get("pace") is not None else None,
                "ortg": float(r["ortg"]) if r.get("ortg") is not None else None,
                "drtg": float(r["drtg"]) if r.get("drtg") is not None else None,
                "net_rating": float(r["net_rating"]) if r.get("net_rating") is not None else None,
                "pace_rank": int(r["pace_rank"]) if r.get("pace_rank") is not None else None,
                "ortg_rank": int(r["ortg_rank"]) if r.get("ortg_rank") is not None else None,
                "drtg_rank": int(r["drtg_rank"]) if r.get("drtg_rank") is not None else None,
                "pts_per_game": float(r["pts_per_game"]) if r.get("pts_per_game") is not None else None,
                "opp_pts_per_game": float(r["opp_pts_per_game"]) if r.get("opp_pts_per_game") is not None else None,
                "is_preseason_empty": bool(r.get("is_preseason_empty", False)),
                "updated_at": now_utc,
            })

        # Process in chunks of 500 for SQLite parameter limits
        chunk_size = 500
        statements = []
        for i in range(0, len(normalized), chunk_size):
            chunk = normalized[i : i + chunk_size]
            stmt = sqlite_insert(TeamRating).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["season", "team_id"],
                set_={
                    "team_name": stmt.excluded.team_name,
                    "team_abbreviation": stmt.excluded.team_abbreviation,
                    "pace": stmt.excluded.pace,
                    "ortg": stmt.excluded.ortg,
                    "drtg": stmt.excluded.drtg,
                    "net_rating": stmt.excluded.net_rating,
                    "pace_rank": stmt.excluded.pace_rank,
                    "ortg_rank": stmt.excluded.ortg_rank,
                    "drtg_rank": stmt.excluded.drtg_rank,
                    "pts_per_game": stmt.excluded.pts_per_game,
                    "opp_pts_per_game": stmt.excluded.opp_pts_per_game,
                    "is_preseason_empty": stmt.excluded.is_preseason_empty,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            statements.append(stmt)

        await self._execute_write(statements)
        return len(normalized)
