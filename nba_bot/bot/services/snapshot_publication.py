"""Application entrypoint for atomic snapshot publication and projections."""

from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.projections.accepted import apply_accepted_snapshot
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import ClaimedJob, SnapshotInput


class SnapshotPublicationService:
    """Choose transactional projections while the repository owns commit/rollback."""

    def __init__(self, session: AsyncSession) -> None:
        self.repository = SyncRepository(session)

    async def publish(
        self, observation: SnapshotInput, *, job: ClaimedJob | None = None
    ) -> tuple[int, bool, str | None]:
        prepare = None
        if observation.kind == "get_player_game_batch":
            from bot.services.player_batch_validation import prepare_batch_publication

            prepare = prepare_batch_publication
        return await self.repository.publish(
            observation, job=job, projector=apply_accepted_snapshot, prepare=prepare
        )
