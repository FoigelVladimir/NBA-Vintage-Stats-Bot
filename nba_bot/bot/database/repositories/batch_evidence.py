"""Bounded local references for player-game publication; no service imports."""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import DataSnapshot, PlayerGameLogRecord
from bot.schemas.batch_validation import (
    BatchDayReference,
    BatchGameReference,
    BatchKnownPlayer,
    SnapshotReference,
)
from bot.schemas.operations import request_key
from bot.schemas.player_game_batch import PlayerGameBatch
from bot.schemas.scoreboard import (
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    GameStatus,
    ScoreboardDTO,
)
from bot.schemas.stats import GameLogEntryDTO
from bot.schemas.sync import StoredSnapshot


def _reference(snapshot: StoredSnapshot) -> SnapshotReference:
    return SnapshotReference(
        snapshot_id=snapshot.snapshot_id,
        data_key=snapshot.data_key,
        sha256=snapshot.content_sha256,
    )


async def batch_references(
    session: AsyncSession, batch: PlayerGameBatch, *, now: datetime
) -> tuple[BatchDayReference, ...]:
    from bot.database.repositories.sync import SyncRepository, unblocked

    repo = SyncRepository(session)
    raw_games = {row.entry.game_id: row.entry.game_date for row in batch.rows}
    if len(raw_games) > 150:
        raise ValueError("too many games in bounded player window")
    days = []
    current = batch.date_from
    while current <= batch.date_to:
        saved = await repo.latest(
            request_key("get_scoreboard", {"game_date": current.isoformat()})
        )
        board = ScoreboardDTO.model_validate(saved.payload["value"]) if saved else None
        if board is not None and board.date_str != current.isoformat():
            board = None
        games: list[tuple[str, GameScoreEntryDTO | None]] = (
            [(game.game_id, game) for game in board.games] if board else []
        )
        listed_ids = {gid for gid, _ in games}
        for game_id, game_day in raw_games.items():
            if game_id is not None and game_day == current.isoformat():
                if game_id not in listed_ids:
                    games.append((game_id, None))
        if len(games) > 150:
            raise ValueError("too many reference games")
        references = []
        for game_id, game in games:
            box_snapshot = await repo.latest(
                request_key("get_game_box_score", {"game_id": game_id})
            )
            box = None
            evidence = [_reference(saved)] if saved else []
            previous_players = []
            known_result = await session.execute(
                select(PlayerGameLogRecord, DataSnapshot)
                .join(DataSnapshot, DataSnapshot.id == PlayerGameLogRecord.snapshot_id)
                .where(PlayerGameLogRecord.game_id == game_id, unblocked())
                .limit(201)
            )
            known_rows = list(known_result)
            if len(known_rows) > 200:
                raise ValueError("too many stored participants in one game")
            for known, proof in known_rows:
                previous_players.append(
                    BatchKnownPlayer(
                        player_id=known.player_id,
                        entry=GameLogEntryDTO.model_validate(known.entry),
                    )
                )
                evidence.append(
                    SnapshotReference(
                        snapshot_id=proof.id,
                        data_key=proof.data_key,
                        sha256=proof.content_sha256,
                    )
                )
            if (
                box_snapshot
                and box_snapshot.game_status == "final"
                and box_snapshot.coverage_status == "complete"
            ):
                candidate = GameBoxScoreDTO.model_validate(
                    box_snapshot.payload["value"]
                )
                if (
                    candidate.game_id == game_id
                    and candidate.game_date[:10] == current.isoformat()
                    and candidate.status == "final"
                    and (
                        game is None
                        or (candidate.home_team.team_id, candidate.away_team.team_id)
                        == (game.home_team_id, game.away_team_id)
                    )
                ):
                    box = candidate
                    evidence.append(_reference(box_snapshot))
                    game = GameScoreEntryDTO(
                        game_id=game_id,
                        status=GameStatus.FINAL,
                        home_team_id=box.home_team.team_id,
                        home_team_name=box.home_team.team_name,
                        home_team_tri=box.home_team.team_tri,
                        home_score=box.home_team.total_score,
                        away_team_id=box.away_team.team_id,
                        away_team_name=box.away_team.team_name,
                        away_team_tri=box.away_team.team_tri,
                        away_score=box.away_team.total_score,
                    )
            if game is not None:
                references.append(
                    BatchGameReference(
                        day=current,
                        game=game,
                        final_box=box,
                        score_confirmed=box is not None
                        or bool(
                            saved and saved.fetched_at >= now - timedelta(minutes=5)
                        ),
                        references=tuple(evidence),
                        previous_players=tuple(previous_players),
                    )
                )
        days.append(
            BatchDayReference(
                day=current,
                complete=bool(
                    saved
                    and saved.coverage_status == "complete"
                    and board
                    and board.date_str == current.isoformat()
                    and all(
                        gid in {game.game_id for game in board.games}
                        for gid, game_day in raw_games.items()
                        if game_day == current.isoformat()
                    )
                ),
                games=tuple(references),
                reference=_reference(saved) if saved else None,
            )
        )
        current += timedelta(days=1)
    return tuple(days)
