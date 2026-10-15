"""Coordinate local batch evidence and pure per-game decisions."""

import logging
from collections import Counter
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.batch_evidence import batch_references
from bot.domain.batch_validation import evaluate_batch
from bot.schemas.batch_validation import BatchValidationReport
from bot.schemas.player_game_batch import PlayerGameBatch
from bot.schemas.sync import SnapshotInput
from bot.services.sync_validators import SessionFactory


async def validate_daily_games(
    batch: PlayerGameBatch, session_factory: SessionFactory
) -> BatchValidationReport:
    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        days = await batch_references(session, batch, now=now)
    return evaluate_batch(batch, days, checked_at=now)


async def prepare_batch_publication(
    session: AsyncSession, observation: SnapshotInput
) -> SnapshotInput:
    """Recompute under the writer transaction; never trust a supplied report."""
    batch = PlayerGameBatch.model_validate(observation.payload["value"])
    now = datetime.now(timezone.utc)
    days = await batch_references(session, batch, now=now)
    report = evaluate_batch(batch, days, checked_at=now)
    logging.getLogger(__name__).info(
        "[BATCH VALIDATION] complete=%s games=%d decisions=%s resolved_by_final=%d",
        report.complete,
        len(report.decisions),
        dict(Counter(item.status for item in report.decisions)),
        sum(item.resolved_by_final for item in report.decisions),
    )
    return observation.model_copy(
        update={
            "coverage_status": "complete" if report.complete else "partial",
            "verification_status": observation.verification_status
            if all(item.status == "confirmed" for item in report.decisions)
            and report.complete
            else "insufficient",
            "payload": {
                **observation.payload,
                "batch_validation": report.model_dump(mode="json"),
            },
        }
    )
