"""Certify a complete local game ledger against official season counting totals."""

import hashlib
import json
from datetime import date, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import DataSnapshot, LivePlayerGame
from bot.domain.publication import observed_fields, rejection_reason
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.schemas.sync import SnapshotInput, StoredSnapshot


async def games(
    session: AsyncSession, player_id: int, season: str
) -> list[LivePlayerGame]:
    from bot.database.repositories.sync import unblocked

    return list(
        await session.scalars(
            select(LivePlayerGame)
            .join(DataSnapshot, DataSnapshot.id == LivePlayerGame.snapshot_id)
            .where(
                LivePlayerGame.player_id == player_id,
                LivePlayerGame.season == season,
                LivePlayerGame.competition == "Regular Season",
                DataSnapshot.accepted.is_(True),
                unblocked(),
            )
        )
    )


async def certify_game_ids(
    session: AsyncSession, player_id: int, stats: dict[str, Any]
) -> list[str] | None:
    rows = await games(session, player_id, stats["season"])
    gp = stats.get("gp")
    if (
        gp == 0
        and not rows
        and all(
            stats.get(field + "_per_game") in (None, 0)
            for field in (
                "pts",
                "reb",
                "ast",
                "fgm",
                "fga",
                "fg3m",
                "fg3a",
                "ftm",
                "fta",
            )
        )
    ):
        return []
    if not gp or len(rows) != gp:
        return None
    for field in ("pts", "reb", "ast", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta"):
        values = [row.statistics.get(field) for row in rows]
        average = stats.get(field + "_per_game")
        if average is None or any(value is None for value in values):
            return None
        if abs(sum(v for v in values if v is not None) - average * gp) > 1e-6:
            return None
    return sorted(row.game_id for row in rows)


async def interval_is_covered(
    session: AsyncSession, previous: StoredSnapshot, new_rows: list[LivePlayerGame]
) -> bool:
    """Do not infer that intervening games were absent from an incomplete ledger."""
    if not new_rows:
        return True
    from bot.database.repositories.sync import SyncRepository
    from bot.schemas.operations import request_key

    day = previous.fetched_at.astimezone(ZoneInfo("America/New_York")).date()
    end = max(date.fromisoformat(row.game_date[:10]) for row in new_rows)
    if any(date.fromisoformat(row.game_date[:10]) < day for row in new_rows):
        return False
    repo = SyncRepository(session)
    while day <= end:
        board = await repo.latest(
            request_key("get_scoreboard", {"game_date": day.isoformat()})
        )
        if (
            board is None
            or board.coverage_status != "complete"
            or board.payload["value"]["date_str"] != day.isoformat()
        ):
            return False
        for game in board.payload["value"]["games"]:
            if not game["game_id"].startswith("002"):
                continue
            protocol = await repo.latest(
                request_key("get_game_box_score", {"game_id": game["game_id"]})
            )
            if (
                protocol is None
                or protocol.coverage_status != "complete"
                or protocol.game_status != "final"
            ):
                return False
            value = protocol.payload["value"]
            if value["game_date"][:10] != day.isoformat() or (
                value["home_team"]["team_id"],
                value["away_team"]["team_id"],
            ) != (game["home_team_id"], game["away_team_id"]):
                return False
        day += timedelta(days=1)
    return True


async def publish_certified_season(
    session: AsyncSession, player_id: int, season: str, observation: SnapshotInput
) -> None:
    from bot.database.repositories.sync import SyncRepository
    from bot.schemas.operations import request_key

    key = request_key("get_current_season_stats", {"player_id": player_id})
    previous = await SyncRepository(session).latest(key)
    if previous is None or "coverage_game_ids" not in previous.payload:
        return
    if observation.fetched_at <= previous.fetched_at:
        return
    rows = await games(session, player_id, season)
    baseline_ids = set(previous.payload["coverage_game_ids"])
    prior_rows = [row for row in rows if row.game_id in baseline_ids]
    # Missing prior games or an older newly discovered game invalidate coverage.
    if len(prior_rows) != len(baseline_ids):
        return
    cutoff = max((row.game_date for row in prior_rows), default="")
    if any(row.game_id not in baseline_ids and row.game_date < cutoff for row in rows):
        return
    new_rows = [row for row in rows if row.game_id not in baseline_ids]
    if not await interval_is_covered(session, previous, new_rows):
        return
    if not rows:
        return
    gp = len(rows)
    values = dict(previous.payload["value"])
    values.update(gp=gp, observed_games_only=False)
    for field in (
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
    ):
        totals = [row.statistics.get(field) for row in rows]
        values[field + "_per_game"] = (
            sum(v for v in totals if v is not None) / gp
            if all(v is not None for v in totals)
            else None
        )
    seconds = [row.statistics.get("seconds") for row in rows]
    values["min_per_game"] = (
        sum(v for v in seconds if v is not None) / (60 * gp)
        if all(v is not None for v in seconds)
        else None
    )
    for made, attempted, name in (
        ("fgm", "fga", "fg_pct"),
        ("fg3m", "fg3a", "fg3_pct"),
        ("ftm", "fta", "ft_pct"),
    ):
        hits, tries = values[made + "_per_game"], values[attempted + "_per_game"]
        values[name] = hits / tries if hits is not None and tries else None
    # These metrics cannot be copied unchanged from a previous game's averages.
    pts, fga, fta = (
        values["pts_per_game"],
        values["fga_per_game"],
        values["fta_per_game"],
    )
    denominator = (
        2 * (fga + 0.44 * fta) if fga is not None and fta is not None else None
    )
    values["ts_pct"] = pts / denominator if pts is not None and denominator else None
    gm_fields = (
        "pts",
        "fgm",
        "fga",
        "ftm",
        "fta",
        "oreb",
        "dreb",
        "stl",
        "ast",
        "blk",
        "pf",
        "tov",
    )
    if all(values.get(field + "_per_game") is not None for field in gm_fields):
        from bot.analytics.feature_extractor import FeatureExtractor

        values["game_score"] = FeatureExtractor.calculate_game_score(
            **{field: values[field + "_per_game"] for field in gm_fields}
        )
    else:
        values["game_score"] = None
    value = PlayerSeasonStatsDTO.model_validate(values).model_dump(mode="json")
    body = {
        "value": value,
        "coverage_game_ids": sorted(row.game_id for row in rows),
        "responses": observation.payload.get("responses", []),
        "retained_fields": {
            "value.season_coverage": {
                "snapshot_id": previous.snapshot_id,
                "source_sha256": previous.content_sha256,
                "fetched_at": previous.fetched_at.isoformat(),
            }
        },
    }
    derived = SnapshotInput(
        data_key=key,
        kind="get_current_season_stats",
        payload=body,
        source="nba:final-derived",
        source_family="nba",
        source_version="1",
        fetched_at=observation.fetched_at,
        fresh_until=observation.fetched_at + timedelta(days=1),
        coverage_status="complete",
        verification_status="source_matched",
        known_fields=observed_fields(value),
    )
    if rejection_reason(derived, previous) is not None:
        return
    from bot.database.repositories.sync import utc_naive

    encoded = json.dumps(
        body, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    session.add(
        DataSnapshot(
            data_key=key,
            kind=derived.kind,
            payload=body,
            source=derived.source,
            source_family=derived.source_family,
            source_version=derived.source_version,
            fetched_at=utc_naive(derived.fetched_at),
            fresh_until=utc_naive(derived.fresh_until)
            if derived.fresh_until is not None
            else None,
            content_sha256=hashlib.sha256(encoded.encode()).hexdigest(),
            coverage_status="complete",
            verification_status="source_matched",
            known_fields=sorted(derived.known_fields),
            accepted=True,
        )
    )
