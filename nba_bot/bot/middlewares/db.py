"""Database session middleware providing Dependency Injection for handlers."""
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.league_context_repository import LeagueContextRepository
from bot.database.repositories.player import PlayerRepository
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository


class DatabaseSessionMiddleware(BaseMiddleware):
    """Middleware for injecting AsyncSession and repositories into handler data kwargs."""

    def __init__(self, session_maker: async_sessionmaker) -> None:
        """Initialize middleware with session maker factory.

        Args:
            session_maker: SQLAlchemy async_sessionmaker instance.
        """
        super().__init__()
        self.session_maker = session_maker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Wrap event execution inside an active database session lifecycle."""
        async with self.session_maker() as session:
            data["session"] = session
            data["player_repo"] = PlayerRepository(session)
            data["team_repo"] = TeamRepository(session)
            data["archive_repo"] = ArchiveRepository(session)
            data["league_context_repo"] = LeagueContextRepository(session)
            user_pref_repo = UserPreferenceRepository(session)
            data["user_pref_repo"] = user_pref_repo
            data["user_preference_repo"] = user_pref_repo
            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise
