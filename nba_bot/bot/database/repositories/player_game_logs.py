"""Recent games from accepted observations; archive facts are never mutated."""
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone

from sqlalchemy import bindparam, select, exists, or_
from sqlalchemy.dialects.sqlite import insert

from bot.database.models import PlayerGameLogRecord, SourceIssue
from bot.schemas.stats import GameLogEntryDTO


_RECENT_GAMES = select(PlayerGameLogRecord).where(
    PlayerGameLogRecord.player_id == bindparam("recent_player"),
    PlayerGameLogRecord.competition == bindparam("recent_competition"),
    ~exists(select(SourceIssue.id).where(
        SourceIssue.source == PlayerGameLogRecord.source,
        SourceIssue.blocks_publication.is_(True),
        or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == PlayerGameLogRecord.data_key))),
).order_by(PlayerGameLogRecord.game_date.desc(), PlayerGameLogRecord.game_id.desc()
).limit(bindparam("recent_limit"))
_RECENT_SEASON_GAMES = _RECENT_GAMES.where(
    PlayerGameLogRecord.season == bindparam("recent_season"))


class PlayerGameLogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @classmethod
    async def bootstrap_recent(cls, session_factory) -> int:
        """Reuse existing evidence once upgraded; do not invent a fresh API timestamp."""
        from datetime import timedelta
        from bot.database.models import DataSnapshot
        from bot.database.repositories.sync import unblocked
        from bot.database.write_operations import write_transaction
        from bot.schemas.sync import SnapshotInput
        cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).date().isoformat()
        async with session_factory() as session:
            snapshots = list(await session.scalars(select(DataSnapshot).where(
                DataSnapshot.kind == "get_game_box_score", DataSnapshot.accepted.is_(True),
                DataSnapshot.game_status == "final", DataSnapshot.coverage_status == "complete", unblocked())
                .order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc()).limit(100)))
            eligible = [row for row in snapshots if row.payload["value"]["game_date"][:10] >= cutoff]
            async def apply(write_session):
                for row in eligible:
                    observation = SnapshotInput(data_key=row.data_key, kind=row.kind, payload=row.payload,
                        source=row.source, source_version=row.source_version, source_family=row.source_family,
                        fetched_at=row.fetched_at.replace(tzinfo=timezone.utc),
                        coverage_status=row.coverage_status, game_status=row.game_status)
                    await cls(write_session).publish(observation, row.id)
            await write_transaction(session, apply)
        return len(eligible)

    async def upsert(self, player_id: int, entry: GameLogEntryDTO, *, fetched_at: datetime,
                     snapshot_id: int, source: str = "nba:upstream", data_key: str = "") -> None:
        stamp = fetched_at.astimezone(timezone.utc).replace(tzinfo=None)
        statement = insert(PlayerGameLogRecord).values(
            game_id=entry.game_id, player_id=player_id, season=entry.season_id,
            competition=entry.season_type, game_date=entry.game_date,
            entry=entry.model_dump(mode="json"), fetched_at=stamp, snapshot_id=snapshot_id,
            source=source, data_key=data_key)
        await self.session.execute(statement.on_conflict_do_update(
            index_elements=["game_id", "player_id"],
            set_={name: getattr(statement.excluded, name) for name in
                  ("season", "competition", "game_date", "entry", "fetched_at", "snapshot_id", "source", "data_key")},
            where=PlayerGameLogRecord.fetched_at < stamp))

    async def recent(self, player_id: int, competition: str, *, season: str | None = None,
                     limit: int = 100) -> list[PlayerGameLogRecord]:
        statement = _RECENT_GAMES
        parameters: dict[str, object] = {"recent_player": player_id,
            "recent_competition": competition, "recent_limit": limit}
        if season:
            statement = _RECENT_SEASON_GAMES
            parameters["recent_season"] = season
        return list(await self.session.scalars(statement, parameters))

    async def publish(self, observation, snapshot_id: int) -> None:
        if observation.kind == "get_player_game_batch":
            from bot.schemas.player_game_batch import PlayerGameBatch
            batch = PlayerGameBatch.model_validate(observation.payload["value"])
            from bot.schemas.batch_validation import BatchValidationReport

            report = (BatchValidationReport.model_validate(observation.payload["batch_validation"])
                      if "batch_validation" in observation.payload else None)
            from bot.schemas.operations import request_key
            from bot.database.repositories.sync import SyncRepository
            blocked_games = set()
            stamp = observation.fetched_at.astimezone(timezone.utc).replace(tzinfo=None)
            for game_id in {row.entry.game_id for row in batch.rows}:
                if report is not None and game_id not in report.admitted_game_ids:
                    blocked_games.add(game_id)
                    continue
                box = await SyncRepository(self.session).latest(request_key("get_game_box_score", {"game_id": game_id}))
                if box and (box.fetched_at >= observation.fetched_at or
                            (report is not None and box.game_status == "final" and box.coverage_status == "complete")):
                    blocked_games.add(game_id)
                    continue
                if observation.coverage_status == "complete" or report is not None:
                    from sqlalchemy import delete
                    await self.session.execute(delete(PlayerGameLogRecord).where(
                        PlayerGameLogRecord.game_id == game_id, PlayerGameLogRecord.fetched_at < stamp))
            for row in batch.rows:
                if row.entry.game_id in blocked_games or not 1610612737 <= row.team_id <= 1610612766:
                    continue
                await self.upsert(row.player_id, row.entry, fetched_at=observation.fetched_at,
                                  snapshot_id=snapshot_id, source=observation.source, data_key=observation.data_key)
        elif (observation.kind == "get_game_box_score" and observation.game_status == "final"
              and observation.coverage_status == "complete"):
            from bot.schemas.scoreboard import GameBoxScoreDTO, _parse_boxscore_minutes_to_seconds
            box = GameBoxScoreDTO.model_validate(observation.payload["value"])
            competition = {"001": "Pre Season", "002": "Regular Season", "004": "Playoffs"}.get(box.game_id[:3])
            if competition is None:
                return
            day = datetime.fromisoformat(box.game_date[:10])
            year = day.year if day.month >= 7 else day.year - 1
            season = f"{year}-{(year + 1) % 100:02d}"
            # A complete protocol replaces its participant set, including late DNP corrections.
            from sqlalchemy import delete
            newer = await self.session.scalar(select(PlayerGameLogRecord.game_id).where(
                PlayerGameLogRecord.game_id == box.game_id,
                PlayerGameLogRecord.fetched_at >= observation.fetched_at.astimezone(timezone.utc).replace(tzinfo=None)).limit(1))
            if newer:
                return
            await self.session.execute(delete(PlayerGameLogRecord).where(PlayerGameLogRecord.game_id == box.game_id))
            for team, opponent, home in ((box.home_team, box.away_team, True),
                                         (box.away_team, box.home_team, False)):
                for player in team.all_players:
                    seconds = _parse_boxscore_minutes_to_seconds(player.minutes)
                    if player.is_dnp or seconds <= 0:
                        continue
                    entry = GameLogEntryDTO(
                        game_id=box.game_id, game_date=box.game_date[:10], season_id=season,
                        season_type=competition,
                        game_badge={"Pre Season": "⚡️ PRE", "Playoffs": "🏆 ПО", "Regular Season": "🏀 РЕГ"}[competition],
                        matchup=f"{team.team_tri} {'vs.' if home else '@'} {opponent.team_tri}",
                        wl=("W" if team.total_score > opponent.total_score else "L")
                        if team.total_score is not None and opponent.total_score is not None else "—", min=round(seconds / 60),
                        pts=player.pts, reb=player.reb, ast=player.ast, stl=player.stl, blk=player.blk,
                        fg_pct=player.fgm / player.fga if player.fgm is not None and player.fga else None)
                    await self.upsert(player.player_id, entry, fetched_at=observation.fetched_at,
                                      snapshot_id=snapshot_id, source=observation.source, data_key=observation.data_key)
