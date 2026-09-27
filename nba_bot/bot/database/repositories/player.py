"""Player repository for interacting with the players table."""
from typing import Any, Optional, Sequence
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import Player
from bot.database.repositories.base import BaseRepository


class PlayerRepository(BaseRepository[Player]):
    """Repository handling database operations for NBA players."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Player, session)

    async def get_active_players(self) -> Sequence[Player]:
        """Retrieve only currently active NBA players.

        Returns:
            Sequence of active Player records.
        """
        stmt = select(Player).where(Player.is_active.is_(True))
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_name(self, full_name: str) -> Optional[Player]:
        """Find a player by exact full_name.

        Args:
            full_name: Full name string (e.g. 'LeBron James').

        Returns:
            Player if found, None otherwise.
        """
        stmt = select(Player).where(Player.full_name == full_name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def bulk_upsert(self, players_data: list[dict[str, Any]], chunk_size: int = 500) -> int:
        """Insert or update player records in chunks using SQLite ON CONFLICT DO UPDATE.

        Args:
            players_data: List of dictionaries matching Player columns.
            chunk_size: Number of items per batch insert.

        Returns:
            Number of items processed.
        """
        if not players_data:
            return 0

        for i in range(0, len(players_data), chunk_size):
            chunk = players_data[i:i + chunk_size]
            stmt = insert(Player).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Player.id],
                set_={
                    "full_name": stmt.excluded.full_name,
                    "first_name": stmt.excluded.first_name,
                    "last_name": stmt.excluded.last_name,
                    "is_active": stmt.excluded.is_active,
                    "team_id": stmt.excluded.team_id,
                }
            )
            await self.session.execute(stmt)

        await self.session.commit()
        return len(players_data)
