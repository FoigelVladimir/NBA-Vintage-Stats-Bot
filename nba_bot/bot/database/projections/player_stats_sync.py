"""Atomic per-game ingestion. Recompute contributions instead of blindly adding totals.

Only the observed games are counted; incomplete coverage is never presented as
certified career or complete season data. Official snapshots remain authoritative.
"""

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import (
    DataSnapshot,
    LivePlayerGame,
    LivePlayerSeason,
    Player,
    SourceIssue,
)
from bot.schemas.scoreboard import GameBoxScoreDTO, _parse_boxscore_minutes_to_seconds
from bot.schemas.sync import SnapshotInput

FIELDS = (
    "pts",
    "reb",
    "ast",
    "stl",
    "blk",
    "fgm",
    "fga",
    "fg3m",
    "fg3a",
    "ftm",
    "fta",
    "tov",
    "oreb",
    "dreb",
    "pf",
    "plus_minus",
)


class PlayerStatsIncrementalUpdater:
    @staticmethod
    async def publish_official_batch(
        session: AsyncSession, observation: SnapshotInput
    ) -> None:
        if observation.kind not in (
            "get_active_player_stats",
            "get_active_player_advanced",
        ):
            return
        from bot.database.repositories.sync import SyncRepository, utc_naive
        from bot.domain.publication import observed_fields, publication_fields
        from bot.schemas.operations import current_season, request_key

        active = set(
            await session.scalars(select(Player.id).where(Player.is_active.is_(True)))
        )
        for raw_id, stats in observation.payload["value"].items():
            pid = int(raw_id)
            if pid not in active or stats["season"] != current_season():
                continue
            operation = (
                "get_current_season_stats"
                if observation.kind == "get_active_player_stats"
                else "get_advanced_stats"
            )
            key = request_key(operation, {"player_id": pid})
            previous = await SyncRepository(session).latest(key)
            if previous and previous.fetched_at >= observation.fetched_at:
                continue
            from sqlalchemy import or_

            blocked = await session.scalar(
                select(SourceIssue.id)
                .where(
                    SourceIssue.source == observation.source,
                    SourceIssue.blocks_publication.is_(True),
                    or_(SourceIssue.data_key.is_(None), SourceIssue.data_key == key),
                )
                .limit(1)
            )
            if blocked:
                continue
            fields = observed_fields(stats)
            if previous and not fields.issuperset(
                publication_fields(
                    previous.kind, previous.payload, previous.known_fields
                )
            ):
                continue
            body = {
                "value": stats,
                "responses": observation.payload.get("responses", []),
            }
            if operation == "get_current_season_stats":
                from bot.database.projections.season_coverage import certify_game_ids

                ids = await certify_game_ids(session, pid, stats)
                if ids is not None:
                    body["coverage_game_ids"] = ids
                    body["coverage_responses"] = observation.payload.get(
                        "responses", []
                    )

            encoded = json.dumps(
                body,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            )
            session.add(
                DataSnapshot(
                    data_key=key,
                    kind=operation,
                    payload=body,
                    source=observation.source,
                    source_version=observation.source_version,
                    source_family=observation.source_family,
                    content_sha256=hashlib.sha256(encoded.encode()).hexdigest(),
                    fetched_at=utc_naive(observation.fetched_at),
                    fresh_until=utc_naive(observation.fresh_until)
                    if observation.fresh_until
                    else None,
                    coverage_status="complete",
                    verification_status=observation.verification_status,
                    known_fields=sorted(fields),
                    game_status=None,
                    accepted=True,
                )
            )

    @staticmethod
    async def batch_upsert_game_performance(
        session: AsyncSession, observation: SnapshotInput, snapshot_id: int
    ) -> None:
        if (
            observation.kind != "get_game_box_score"
            or observation.game_status != "final"
        ):
            return
        if observation.coverage_status != "complete":
            return
        box = GameBoxScoreDTO.model_validate(observation.payload["value"])
        if not box.game_id.startswith(("002", "004")):
            return
        # Derive the season from the attested game date, never from today's clock.
        day = datetime.fromisoformat(box.game_date[:10])
        year = day.year if day.month >= 7 else day.year - 1
        season = f"{year}-{(year + 1) % 100:02d}"
        competition = "Playoffs" if box.game_id.startswith("004") else "Regular Season"
        old = list(
            (
                await session.execute(
                    select(
                        LivePlayerGame.player_id,
                        LivePlayerGame.season,
                        LivePlayerGame.competition,
                    ).where(LivePlayerGame.game_id == box.game_id)
                )
            ).all()
        )
        affected: set[tuple[int, str, str]] = {
            (row.player_id, row.season, row.competition) for row in old
        }
        await session.execute(
            delete(LivePlayerGame).where(LivePlayerGame.game_id == box.game_id)
        )
        for team in (box.home_team, box.away_team):
            for player in team.all_players:
                seconds = _parse_boxscore_minutes_to_seconds(player.minutes)
                if player.player_id <= 0 or player.is_dnp or seconds <= 0:
                    continue
                stats = {field: getattr(player, field) for field in FIELDS}
                for made, attempted in (
                    ("fgm", "fga"),
                    ("fg3m", "fg3a"),
                    ("ftm", "fta"),
                ):
                    if (
                        stats[made] is not None
                        and stats[attempted] is not None
                        and stats[made] > stats[attempted]
                    ):
                        raise ValueError("made shots exceed attempted shots")
                stats["seconds"] = seconds
                session.add(
                    LivePlayerGame(
                        game_id=box.game_id,
                        player_id=player.player_id,
                        season=season,
                        competition=competition,
                        team_id=team.team_id,
                        game_date=box.game_date,
                        statistics=stats,
                        snapshot_id=snapshot_id,
                    )
                )
                affected.add((player.player_id, season, competition))
        await session.flush()
        for pid, period, season_type in affected:
            rows = list(
                await session.scalars(
                    select(LivePlayerGame.statistics).where(
                        LivePlayerGame.player_id == pid,
                        LivePlayerGame.season == period,
                        LivePlayerGame.competition == season_type,
                    )
                )
            )
            totals = {
                field: sum(row[field] for row in rows)
                if all(row[field] is not None for row in rows)
                else None
                for field in (*FIELDS, "seconds")
            }
            totals["gp"] = len(rows)
            await session.execute(
                insert(LivePlayerSeason)
                .values(
                    player_id=pid,
                    season=period,
                    competition=season_type,
                    totals=totals,
                    updated_at=observation.fetched_at.astimezone(timezone.utc).replace(
                        tzinfo=None
                    ),
                )
                .on_conflict_do_update(
                    index_elements=["player_id", "season", "competition"],
                    set_={
                        "totals": totals,
                        "updated_at": observation.fetched_at.astimezone(
                            timezone.utc
                        ).replace(tzinfo=None),
                    },
                )
            )

        if competition == "Regular Season":
            from bot.database.projections.season_coverage import (
                publish_certified_season,
            )

            for pid, period, season_type in affected:
                if season_type == "Regular Season":
                    await publish_certified_season(session, pid, period, observation)
