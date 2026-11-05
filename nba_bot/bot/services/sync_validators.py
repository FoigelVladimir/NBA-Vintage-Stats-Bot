"""Source validation and local phase references, independent of fetch orchestration."""

import json
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime, timezone
from typing import Any

from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from bot.schemas.operations import current_season, request_key
from bot.schemas.scoreboard import GameBoxScoreDTO
from bot.schemas.sync import StoredSnapshot
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO

SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def validate_box(box: GameBoxScoreDTO) -> None:
    if box.status not in ("scheduled", "live", "final"):
        raise ValueError("invalid game phase")
    if box.home_team.team_id == box.away_team.team_id:
        raise ValueError("duplicate game teams")
    if box.status in ("live", "final") and not (
        box.home_team.all_players or box.away_team.all_players
    ):
        from bot.live.boxscore_contract import IncompleteBoxScoreError

        raise IncompleteBoxScoreError(
            "Player statistics are unavailable for a started game"
        )
    identities = [
        p.player_id for t in (box.home_team, box.away_team) for p in t.all_players
    ]
    if len(identities) != len(set(identities)) or any(pid <= 0 for pid in identities):
        raise ValueError("invalid game player identities")
    for team in (box.home_team, box.away_team):
        if team.game_id != box.game_id or team.total_score < 0:
            raise ValueError("invalid team identity or score")
        ids = [p.player_id for p in team.all_players]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate boxscore players")
        if any(p.pts < 0 or p.reb < 0 or p.ast < 0 for p in team.all_players):
            raise ValueError("negative player statistics")
        # In-progress quarter totals may lag; only reject impossible excess.
        if sum(team.periods) + sum(team.ot) > team.total_score:
            raise ValueError("quarter totals exceed game score")
        if (
            box.status == "final"
            and team.periods
            and sum(team.periods) + sum(team.ot) != team.total_score
        ):
            raise ValueError("inconsistent final quarter totals")


def validate_standings_snapshot(value: LeagueStandingsDTO | None, season: str) -> None:
    if value is None or value.season != season:
        raise ValueError("standings season mismatch")
    teams = value.east + value.west
    if len(value.east) != 15 or len(value.west) != 15 or value.unclassified:
        raise ValueError("standings require 15 confirmed teams per conference")
    if len({t.team_id for t in teams}) != 30 or any(t.team_id <= 0 for t in teams):
        raise ValueError("standings identities must be unique")
    if {t.team_id for t in teams} != set(range(1610612737, 1610612767)):
        raise ValueError("standings contain unknown current NBA teams")
    for conference, rows in (("east", value.east), ("west", value.west)):
        if any(t.conference.lower() != conference for t in rows):
            raise ValueError("standings conference mismatch")
        if any(
            t.wins is None
            or t.losses is None
            or min(t.wins, t.losses) < 0
            or t.wins + t.losses > 82
            for t in rows
        ):
            raise ValueError("invalid standings record")
        if {t.rank for t in rows} != set(range(1, 16)):
            raise ValueError("invalid conference ranks")
        leader = next(t for t in rows if t.rank == 1)
        assert leader.wins is not None and leader.losses is not None
        for t in rows:
            assert t.wins is not None and t.losses is not None
            games = t.wins + t.losses
            if t.win_pct is None or not 0 <= t.win_pct <= 1:
                raise ValueError("invalid standings percentage")
            if games and abs(t.win_pct - t.wins / games) > 0.001:
                raise ValueError("standings percentage conflicts with record")
            if t.games_back != "-" and float(t.games_back) < 0:
                raise ValueError("invalid games back")
            expected_gb = ((leader.wins - t.wins) + (t.losses - leader.losses)) / 2
            actual_gb = 0 if t.games_back == "-" else float(t.games_back)
            if abs(actual_gb - expected_gb) > 0.01:
                raise ValueError("games back conflicts with record")
    if sum(t.wins for t in teams if t.wins is not None) != sum(
        t.losses for t in teams if t.losses is not None
    ):
        raise ValueError("standings wins and losses unbalanced")


async def align_box_with_scoreboard(
    value: GameBoxScoreDTO,
    session_factory: SessionFactory,
    *,
    source_date_verified: bool = False,
    require_phase_reference: bool = True,
    independent_phase: bool = False,
) -> tuple[GameBoxScoreDTO, dict[str, Any] | None]:
    """Traditional box endpoints may omit phase/date; a matched saved board attests them."""
    from sqlalchemy import func, select, true

    from bot.database.models import DataSnapshot
    from bot.database.repositories.sync import unblocked

    games = (
        func.json_each(DataSnapshot.payload, "$.value.games")
        .table_valued("value")
        .alias("game")
    )
    async with session_factory() as session:
        row = (
            await session.execute(
                select(DataSnapshot, games.c.value.label("matched_game"))
                .join(games, true())
                .where(
                    DataSnapshot.kind == "get_scoreboard",
                    DataSnapshot.accepted.is_(True),
                    unblocked(),
                    func.json_extract(games.c.value, "$.game_id") == value.game_id,
                )
                .order_by(DataSnapshot.fetched_at.desc(), DataSnapshot.id.desc())
                .limit(1)
            )
        ).first()
    if row is None:
        if require_phase_reference and not source_date_verified:
            raise ValueError("Stats boxscore requires a matching accepted scoreboard")
        return value, None
    stored, raw_game = row
    game = json.loads(raw_game)
    if (game["home_team_id"], game["away_team_id"]) != (
        value.home_team.team_id,
        value.away_team.team_id,
    ):
        raise ValueError("boxscore teams conflict with matched scoreboard")
    if source_date_verified and value.game_date != stored.payload["value"]["date_str"]:
        raise ValueError("CDN game date conflicts with matched scoreboard")
    if independent_phase:
        # The dated NBA.com game page attests its own phase. An older daily
        # board cannot gate LIVE or FINAL, but a confirmed FINAL cannot regress.
        if game["status"] == "final" and value.status != "final":
            raise ValueError("NBA page would regress a confirmed final game")
        return value, {
            "snapshot_id": stored.id,
            "sha256": stored.content_sha256,
            "game_id": value.game_id,
            "game_date": value.game_date,
            "status": game["status"],
            "phase_source": "nba_web_boxscore",
            "fetched_at": stored.fetched_at.replace(tzinfo=timezone.utc).isoformat(),
        }
    updates = {
        "game_date": stored.payload["value"]["date_str"],
        "status": game["status"],
    }
    if (
        datetime.now(timezone.utc) - stored.fetched_at.replace(tzinfo=timezone.utc)
    ).total_seconds() > 180 and game["status"] != "final":
        from bot.database.repositories.sync import SyncRepository

        async with session_factory() as session:
            day = stored.payload["value"]["date_str"]
            await SyncRepository(session).enqueue(
                request_key("get_scoreboard", {"game_date": day}),
                "get_scoreboard",
                {"game_date": day},
                priority=100,
                retry_failed=True,
                respect_retry_at=True,
            )
        from bot.live.boxscore_contract import BoxScoreReferencePendingError

        raise BoxScoreReferencePendingError("boxscore phase reference is stale")
    if source_date_verified and value.status != game["status"]:
        from bot.database.repositories.sync import SyncRepository
        from bot.live.boxscore_contract import BoxScoreReferencePendingError

        async with session_factory() as session:
            day = stored.payload["value"]["date_str"]
            await SyncRepository(session).enqueue(
                request_key("get_scoreboard", {"game_date": day}),
                "get_scoreboard",
                {"game_date": day},
                priority=100,
                retry_failed=True,
                respect_retry_at=True,
            )
        raise BoxScoreReferencePendingError(
            "source phase conflicts with matched scoreboard"
        )
    for side in ("home", "away"):
        team = getattr(value, side + "_team")
        if not team.periods and game.get(side + "_score") == team.total_score:
            updates[side + "_team"] = team.model_copy(
                update={
                    "periods": game.get(side + "_periods", []),
                    "ot": game.get(side + "_ot", []),
                }
            )
    proof = {
        "snapshot_id": stored.id,
        "sha256": stored.content_sha256,
        "status": game["status"],
        "game_id": value.game_id,
        "game_date": updates["game_date"],
        "fetched_at": stored.fetched_at.replace(tzinfo=timezone.utc).isoformat(),
    }
    return value.model_copy(update=updates), proof


async def zero_game_reference(
    session_factory: SessionFactory | None, season: str
) -> tuple[StoredSnapshot | None, Sequence[TeamStandingEntryDTO]]:
    """A fresh accepted 30-team standings response proves no regular games yet."""
    if session_factory is None or season != current_season():
        return None, ()
    from bot.database.repositories.sync import SyncRepository

    async with session_factory() as session:
        stored = await SyncRepository(session).latest(
            request_key("get_standings", {"season": season})
        )
    if (
        stored is None
        or stored.coverage_status != "complete"
        or not stored.fresh_until
        or stored.fresh_until <= datetime.now(timezone.utc)
    ):
        return None, ()
    board: LeagueStandingsDTO | None = TypeAdapter(
        LeagueStandingsDTO | None
    ).validate_python(stored.payload["value"])
    if board is None:
        return None, ()
    validate_standings_snapshot(board, season)
    rows = board.east + board.west
    return (
        (stored, rows)
        if all(row.wins == 0 and row.losses == 0 for row in rows)
        else (None, ())
    )
