"""Persistence projections executed within an accepted snapshot transaction."""

from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.projections.player_stats_sync import PlayerStatsIncrementalUpdater
from bot.database.projections.player_status_sync import (
    apply_regular_debut,
    apply_roster_status,
)
from bot.database.repositories.player_game_logs import PlayerGameLogRepository
from bot.database.team_metadata import apply_team_metadata
from bot.schemas.sync import SnapshotInput


async def apply_accepted_snapshot(
    session: AsyncSession, observation: SnapshotInput, snapshot_id: int, digest: str
) -> None:
    """Apply all derived writes; a failure rolls back the enclosing publication."""
    await PlayerGameLogRepository(session).publish(observation, snapshot_id)
    await apply_team_metadata(session, observation)
    await apply_roster_status(session, observation, snapshot_id, digest)
    await apply_regular_debut(session, observation, digest)
    await PlayerStatsIncrementalUpdater.batch_upsert_game_performance(
        session, observation, snapshot_id
    )
    await PlayerStatsIncrementalUpdater.publish_official_batch(session, observation)
