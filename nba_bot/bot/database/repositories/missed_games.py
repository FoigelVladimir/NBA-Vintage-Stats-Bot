"""Read the two reviewed counts without loading the underlying game evidence."""

import logging

from sqlalchemy import bindparam, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import PlayerSeasonMissedGames
from bot.schemas.missed_games import MissedGamesCount

logger = logging.getLogger(__name__)

_MISSED_GAMES = select(
    PlayerSeasonMissedGames.phase,
    PlayerSeasonMissedGames.missed_games,
    PlayerSeasonMissedGames.through,
).where(
    PlayerSeasonMissedGames.player_id == bindparam("reviewed_player_id"),
    PlayerSeasonMissedGames.season == bindparam("reviewed_season"),
    PlayerSeasonMissedGames.missed_games.is_not(None),
)


async def read_missed_games(
    session: AsyncSession | None, player_id: int, season: str
) -> dict[str, MissedGamesCount]:
    if session is None:
        return {}
    try:
        result = await session.execute(
            _MISSED_GAMES, {"reviewed_player_id": player_id, "reviewed_season": season}
        )
    except SQLAlchemyError as exc:
        logger.warning("Missed games unavailable for season %s: %s", season, type(exc).__name__)
        return {}
    return {
        phase: MissedGamesCount(count, through)
        for phase, count, through in result
        if count is not None
    }
