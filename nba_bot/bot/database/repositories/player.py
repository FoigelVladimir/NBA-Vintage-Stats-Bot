"""Player repository for interacting with the players table."""
from typing import Any, Final, Optional, Sequence
from sqlalchemy import select, case, exists, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from bot.database.models import Player, PlayerStatusEvidence
from bot.database.repositories.base import BaseRepository

# Compatibility symbol; statuses are stored in the configured database.
FORCED_RETIRED_PLAYER_IDS: Final[set[int]] = frozenset()


class PlayerRepository(BaseRepository[Player]):
    """Repository handling database operations for NBA players."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Player, session)

    def _sanitize_player(self, player: Optional[Player]) -> Optional[Player]:
        """Enforce strict retirement status for forced retired players."""
        if player and player.id in FORCED_RETIRED_PLAYER_IDS:
            set_committed_value(player, "is_active", False)
        return player

    async def get_by_id(self, entity_id: Any) -> Optional[Player]:
        """Fetch player by ID with forced retirement protection."""
        player = await super().get_by_id(entity_id)
        return self._sanitize_player(player)

    async def get_all(self, limit: Optional[int] = None, offset: Optional[int] = None) -> Sequence[Player]:
        """Fetch all players with forced retirement protection."""
        players = await super().get_all(limit=limit, offset=offset)
        for p in players:
            if p.id in FORCED_RETIRED_PLAYER_IDS:
                set_committed_value(p, "is_active", False)
        return players

    async def get_search_catalog(self) -> Sequence[Player]:
        players = await self.get_all()
        tables = await self.session.execute(text(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
            "('archive_player_identity', 'archive_player_id_crosswalk')"
        ))
        if len(tables.all()) != 2:
            return players

        links = await self.session.execute(text("""
            SELECT a.internal_id, c.nba_person_id
            FROM archive_player_identity a
            JOIN (
                SELECT bref_player_id, nba_person_id,
                       count(*) OVER (PARTITION BY nba_person_id) AS subjects
                FROM archive_player_id_crosswalk
                WHERE mapping_status='verified_biography_match' AND nba_person_id > 0
            ) c USING (bref_player_id)
            WHERE c.subjects=1 AND a.internal_id < 0
              AND (a.official_nba_id IS NULL OR a.official_nba_id=c.nba_person_id)
        """))
        known = {player.id for player in players}
        aliases = {alias for alias, official in links if official in known}
        return [player for player in players if player.id not in aliases]

    async def get_active_players(self) -> Sequence[Player]:
        """Retrieve only currently active NBA players excluding forced retired veterans.

        Returns:
            Sequence of active Player records.
        """
        stmt = select(Player).where(
            Player.is_active.is_(True),
            Player.id.not_in(FORCED_RETIRED_PLAYER_IDS),
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_by_name(self, full_name: str) -> Optional[Player]:
        """Find a player by exact full_name with forced retirement protection.

        Args:
            full_name: Full name string (e.g. 'LeBron James').

        Returns:
            Player if found, None otherwise.
        """
        stmt = select(Player).where(Player.full_name == full_name)
        result = await self.session.execute(stmt)
        player = result.scalar_one_or_none()
        return self._sanitize_player(player)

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

        statements = []

        all_keys = (
            "id", "full_name", "first_name", "last_name", "is_active", "team_id",
            "position", "jersey", "height", "weight", "draft_info", "college",
            "pts_career", "reb_career", "ast_career", "gp_career",
            "fg_pct", "fg3_pct", "ft_pct", "career_payload"
        )
        for i in range(0, len(players_data), chunk_size):
            chunk = players_data[i:i + chunk_size]
            norm_chunk = []
            for p in chunk:
                item = dict(p)
                for k in all_keys:
                    if k not in item:
                        item[k] = None
                if item.get("id") in FORCED_RETIRED_PLAYER_IDS:
                    item["is_active"] = False
                norm_chunk.append(item)

            stmt = insert(Player).values(norm_chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=[Player.id],
                set_={
                    "full_name": stmt.excluded.full_name,
                    "first_name": stmt.excluded.first_name,
                    "last_name": stmt.excluded.last_name,
                    "is_active": case((exists(select(PlayerStatusEvidence.player_id).where(
                        PlayerStatusEvidence.player_id == stmt.excluded.id,
                        PlayerStatusEvidence.status.in_(('retired','historical','never_played_nba')))), False),
                        (exists(select(PlayerStatusEvidence.player_id).where(
                            PlayerStatusEvidence.player_id == stmt.excluded.id,
                            PlayerStatusEvidence.status == 'unknown')), None),
                        (exists(select(PlayerStatusEvidence.player_id).where(
                            PlayerStatusEvidence.player_id == stmt.excluded.id,
                            PlayerStatusEvidence.status.in_(('active','free_agent')))), True), else_=stmt.excluded.is_active),
                    "team_id": stmt.excluded.team_id,
                    "position": stmt.excluded.position,
                    "jersey": stmt.excluded.jersey,
                    "height": stmt.excluded.height,
                    "weight": stmt.excluded.weight,
                    "draft_info": stmt.excluded.draft_info,
                    "college": stmt.excluded.college,
                    "pts_career": stmt.excluded.pts_career,
                    "reb_career": stmt.excluded.reb_career,
                    "ast_career": stmt.excluded.ast_career,
                    "gp_career": stmt.excluded.gp_career,
                    "fg_pct": stmt.excluded.fg_pct,
                    "fg3_pct": stmt.excluded.fg3_pct,
                    "ft_pct": stmt.excluded.ft_pct,
                    "career_payload": stmt.excluded.career_payload,
                }
            )
            statements.append(stmt)

        await self._execute_write(statements)
        return len(players_data)
