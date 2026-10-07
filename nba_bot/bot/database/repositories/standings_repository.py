"""Standings repository for interacting with historical NBA standings data."""
from bot.utils.season import current_season

from typing import Any, Sequence
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import HistoricalStanding
from bot.database.repositories.base import BaseRepository


class StandingsRepository(BaseRepository[HistoricalStanding]):
    """Repository handling database operations for historical NBA standings."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(HistoricalStanding, session)

    async def get_by_season(self, season: str) -> Sequence[HistoricalStanding]:
        """Fetch all standings entries for a given season ordered by conference and rank."""
        stmt = (
            select(HistoricalStanding)
            .where(HistoricalStanding.season == season)
            .order_by(HistoricalStanding.conference, HistoricalStanding.rank)
        )
        return await self._ordered_unique(stmt, "conference", "rank")

    async def get_by_season_and_conference(self, season: str, conference: str) -> Sequence[HistoricalStanding]:
        """Fetch standings entries for a specific season and conference ordered by rank."""
        stmt = (
            select(HistoricalStanding)
            .where(
                HistoricalStanding.season == season,
                HistoricalStanding.conference == conference,
            )
            .order_by(HistoricalStanding.rank.asc())
        )
        return await self._ordered_unique(stmt, "rank")

    async def bulk_upsert(self, standings_data: list[dict[str, Any]]) -> int:
        """Insert or update historical standings records with idempotency."""
        return await self._replace_seasons(standings_data)

    async def update_standings_from_game(
        self,
        game_id: str,
        home_team_id: int,
        home_score: int,
        away_team_id: int,
        away_score: int,
        season: str | None = None,
    ) -> bool:
        """Update team wins/losses from a completed game result.

        Zero Data Pollution Guard (NBA GameID Convention):
        - '001': Preseason games -> FORBIDDEN (returns False, zero W-L change).
        - '004': Playoff games -> FORBIDDEN (returns False, zero W-L change).
        - '002': Regular Season games -> ALLOWED.
        """
        if not game_id or not game_id.startswith("002"):
            return False

        season = season or current_season()
        winner_id = home_team_id if home_score > away_score else away_team_id
        loser_id = away_team_id if home_score > away_score else home_team_id

        stmt_w = update(HistoricalStanding).where(
            HistoricalStanding.season == season,
            HistoricalStanding.team_id == winner_id,
        ).values(
            wins=HistoricalStanding.wins + 1,
            win_pct=func.round(
                (HistoricalStanding.wins + 1) * 1.0
                / (HistoricalStanding.wins + HistoricalStanding.losses + 1), 3
            ),
        )

        stmt_l = update(HistoricalStanding).where(
            HistoricalStanding.season == season,
            HistoricalStanding.team_id == loser_id,
        ).values(
            losses=HistoricalStanding.losses + 1,
            win_pct=func.round(
                HistoricalStanding.wins * 1.0
                / (HistoricalStanding.wins + HistoricalStanding.losses + 1), 3
            ),
        )
        await self._execute_write([stmt_w, stmt_l])
        return True

    async def record_game_result(
        self,
        game_id: str,
        home_team_id: int,
        home_score: int,
        away_team_id: int,
        away_score: int,
        season: str | None = None,
    ) -> bool:
        """Alias for update_standings_from_game."""
        return await self.update_standings_from_game(
            game_id=game_id,
            home_team_id=home_team_id,
            home_score=home_score,
            away_team_id=away_team_id,
            away_score=away_score,
            season=season,
        )

