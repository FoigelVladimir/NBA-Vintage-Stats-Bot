"""Accepted phase references, durable backpressure and background coverage on isolated SQLite."""

import asyncio
import time
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest
from bot.database.models import Player, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.scoreboard import (
    GameBoxScoreDTO,
    GameScoreEntryDTO,
    ScoreboardDTO,
    TeamBoxScoreDTO,
)
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.cache_service import CacheService
from bot.services.local_stats_provider import (
    LocalStatsProvider,
    current_season,
    request_key,
)
from bot.services.source_policy import SourceBackpressure
from bot.services.sync_sources import align_box_with_scoreboard, source_handlers
from sqlalchemy import select
from test_local_stats_provider import maker as _maker

maker = _maker


@pytest.mark.asyncio
async def test_daily_coverage_enqueues_all_active_and_deduplicates(maker):
    from bot.services.coverage_schedule import DailyCoverageScheduler

    async with maker() as session:
        from bot.database.write_operations import write_transaction

        async def seed(write):
            write.add_all(
                [
                    Player(
                        id=42,
                        full_name="Active",
                        first_name="Active",
                        last_name="Player",
                        is_active=True,
                    ),
                    Player(
                        id=43,
                        full_name="Retired",
                        first_name="Retired",
                        last_name="Player",
                        is_active=False,
                    ),
                ]
            )

        await write_transaction(session, seed)
    scheduler = DailyCoverageScheduler(LocalStatsProvider(session_factory=maker))
    await scheduler.tick(force=True)
    await scheduler.tick(force=True)
    async with maker() as session:
        jobs = list(await session.scalars(select(SyncJob)))
    assert len(jobs) == 8
    assert {job.operation for job in jobs} == {
        "get_player_bio",
        "get_career_stats",
        "get_financial_ledger",
        "get_standings",
        "get_league_leaders",
        "get_league_team_ratings",
        "get_active_player_stats",
        "get_active_player_advanced",
    }
    assert all(job.arguments.get("player_id") != 43 for job in jobs)


@pytest.mark.asyncio
async def test_explicit_current_advanced_reads_published_local_value(maker):
    season = current_season()
    now = datetime.now(timezone.utc)
    async with maker() as session:
        await SyncRepository(session).publish(
            SnapshotInput(
                data_key=request_key("get_advanced_stats", {"player_id": 42}),
                kind="get_advanced_stats",
                payload={"value": {"season": season, "ts_pct": 0.63}},
                source="reference",
                source_family="nba",
                source_version="test",
                fetched_at=now,
                fresh_until=now + timedelta(hours=1),
            )
        )
    value = await LocalStatsProvider(session_factory=maker).get_advanced_stats(
        42, season
    )
    assert value.ts_pct == 0.63 and value.season == season


@pytest.mark.asyncio
async def test_twenty_local_readers_do_not_contact_transport(maker):
    await save_board(maker)
    local = LocalStatsProvider(session_factory=maker)

    async def read():
        started = time.perf_counter()
        value = await local.get_scoreboard("2026-10-06")
        assert value.games[0].game_id == "0012600033"
        return time.perf_counter() - started

    timings = sorted(await asyncio.gather(*(read() for _ in range(20))))
    assert timings[18] < 2
    async with maker() as session:
        jobs = list(await session.scalars(select(SyncJob)))
    assert len(jobs) <= 1


def box():
    gid = "0012600033"
    return GameBoxScoreDTO(
        game_id=gid,
        game_date="",
        status="scheduled",
        home_team=TeamBoxScoreDTO(
            game_id=gid,
            team_id=1,
            team_name="Home",
            team_tri="AAA",
            is_home=True,
            total_score=0,
        ),
        away_team=TeamBoxScoreDTO(
            game_id=gid,
            team_id=2,
            team_name="Away",
            team_tri="BBB",
            is_home=False,
            total_score=0,
        ),
    )


async def save_board(maker, *, phase="live", age=0, home=1):
    board = ScoreboardDTO(
        date_str="2026-10-06",
        games=[
            GameScoreEntryDTO(
                game_id="0012600033",
                home_team_id=home,
                away_team_id=2,
                home_team_name="Home",
                away_team_name="Away",
                home_team_tri="AAA",
                away_team_tri="BBB",
                status=phase,
            )
        ],
    )
    async with maker() as session:
        await SyncRepository(session).publish(
            SnapshotInput(
                data_key=request_key("get_scoreboard", {"game_date": board.date_str}),
                kind="get_scoreboard",
                payload={"value": board.model_dump(mode="json")},
                source="nba:upstream",
                source_family="nba",
                source_version="test",
                fetched_at=datetime.now(timezone.utc) - timedelta(seconds=age),
            )
        )


@pytest.mark.asyncio
async def test_stats_box_requires_reference_and_never_fabricates_date(maker):
    with pytest.raises(ValueError, match="matching accepted scoreboard"):
        await align_box_with_scoreboard(box(), maker)
    await save_board(maker)
    value, proof = await align_box_with_scoreboard(box(), maker)
    assert value.game_date == "2026-10-06" and value.status == "live"
    assert proof["game_id"] == value.game_id and proof["status"] == "live"


@pytest.mark.asyncio
@pytest.mark.parametrize("age,home", [(181, 1), (0, 3)])
async def test_stale_or_wrong_identity_cannot_attest_stats_phase(maker, age, home):
    await save_board(maker, age=age, home=home)
    with pytest.raises(ValueError):
        await align_box_with_scoreboard(box(), maker)


@pytest.mark.asyncio
async def test_durable_pause_survives_new_transport_without_spending_attempt(maker):
    args = {"game_date": "2026-10-06"}
    key = request_key("get_scoreboard", args)
    transport = type("Transport", (), {})()
    transport.cache = CacheService()
    transport.live_source_mode = "stats_only"
    transport.get_scoreboard = AsyncMock(side_effect=SourceBackpressure(403, 3600))
    async with maker() as session:
        await SyncRepository(session).enqueue(key, "get_scoreboard", args)
    worker = BackgroundSyncWorker(
        source_handlers(transport, session_factory=maker), session_factory=maker
    )
    await worker.run_once()
    async with maker() as session:
        assert await SyncRepository(session).latest("source-pause:nba_stats")
        await SyncRepository(session).enqueue(
            request_key("get_scoreboard", {"game_date": "2026-10-07"}),
            "get_scoreboard",
            {"game_date": "2026-10-07"},
        )
    transport.get_scoreboard = AsyncMock(
        side_effect=AssertionError("paused source must not be called")
    )
    restarted = BackgroundSyncWorker(
        source_handlers(transport, session_factory=maker), session_factory=maker
    )
    assert await restarted.run_once()
    transport.get_scoreboard.assert_not_awaited()
    async with maker() as session:
        row = await session.scalar(
            select(SyncJob).where(
                SyncJob.arguments["game_date"].as_string() == "2026-10-07"
            )
        )
        assert (
            row.attempts == 0
            and row.state == "pending"
            and row.last_error == "source_http_403"
        )


@pytest.mark.asyncio
async def test_fallback_invalidates_canonical_key(maker):
    args = {"game_date": "2026-10-06"}
    canonical = request_key("get_scoreboard", args)

    async def fetch(arguments):
        return SnapshotInput(
            data_key=canonical,
            kind="get_scoreboard",
            payload={"value": {"date_str": "2026-10-06", "games": []}},
            source="test",
            source_family="test",
            source_version="1",
            fetched_at=datetime.now(timezone.utc),
        )

    async with maker() as session:
        await SyncRepository(session).enqueue(
            request_key("get_scoreboard_fallback", args),
            "get_scoreboard_fallback",
            args,
        )
    invalidated = AsyncMock()
    worker = BackgroundSyncWorker(
        {"get_scoreboard_fallback": fetch},
        session_factory=maker,
        invalidate=invalidated,
    )
    await worker.run_once()
    invalidated.assert_awaited_once_with(canonical)
