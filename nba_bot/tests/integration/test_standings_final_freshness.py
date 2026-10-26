"""Real SQLite reproduction of standings fetched just before a later FINAL."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from bot.database.models import DataSnapshot, SourceIssue, SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.operations import current_season, request_key
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
from bot.services.coverage_schedule import DailyCoverageScheduler
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.standings_refresh import standings_need_refresh
from sqlalchemy import select

HOME, AWAY = 1610612756, 1610612744


async def save(session, kind, value, stamp, *, accepted=True, coverage="complete"):
    args = {"season": current_season()} if kind == "get_standings" else {"game_id": value["game_id"]}
    row = DataSnapshot(
        data_key=request_key(kind, args), kind=kind, payload={"value": value},
        source="official:test", source_version="1", source_family="test",
        content_sha256="a" * 64, fetched_at=stamp.replace(tzinfo=None),
        fresh_until=(stamp + timedelta(hours=18)).replace(tzinfo=None),
        accepted=accepted, coverage_status=coverage, verification_status="source_matched",
        known_fields=[], game_status="final" if kind == "get_game_box_score" else None,
    )
    session.add(row)
    await session.commit()
    return row


def table(wins=0, losses=1):
    return LeagueStandingsDTO(season=current_season(), west=[TeamStandingEntryDTO(
        team_id=HOME, team_name="Phoenix Suns", abbreviation="PHX", conference="West",
        wins=wins, losses=losses, rank=1, win_pct=wins / (wins + losses),
    )]).model_dump(mode="json")


def final(gid="0022600111", home=131, away=122, day=None):
    return {"game_id": gid, "game_date": day or datetime.now(timezone.utc).date().isoformat(),
            "home_team": {"team_id": HOME, "total_score": home},
            "away_team": {"team_id": AWAY, "total_score": away}}


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["before_final", "lagging_source", "updated", "duplicate", "rejected", "partial", "preseason", "old_season", "quarantined", "expired"])
async def test_final_facts_are_a_freshness_floor_not_a_replacement_table(test_session, case):
    now = datetime.now(timezone.utc)
    stamp = now - timedelta(minutes=10)
    row = await save(test_session, "get_standings", table(1 if case in ("updated", "duplicate") else 0),
                     now - timedelta(hours=3) if case == "expired" else stamp)
    game = final()
    if case == "preseason":
        game["game_id"] = "0012600111"
    if case == "old_season":
        game["game_date"] = f"{int(current_season()[:4]) - 1}-12-01"
    await save(test_session, "get_game_box_score", game,
               stamp + timedelta(minutes=1) if case == "before_final" else stamp - timedelta(minutes=1),
               accepted=case != "rejected", coverage="partial" if case == "partial" else "complete")
    if case == "duplicate":
        await save(test_session, "get_game_box_score", game, stamp - timedelta(seconds=30))
    if case == "quarantined":
        test_session.add(SourceIssue(issue_key="test-quarantine", source="official:test",
            data_key=request_key("get_game_box_score", {"game_id": game["game_id"]}),
            source_sha256="a" * 64, evidence={}, status="disputed", blocks_publication=True,
            recorded_at=now.replace(tzinfo=None)))
        await test_session.commit()
    repo = SyncRepository(test_session)
    snapshot = await repo.latest(row.data_key)
    assert await standings_need_refresh(repo, snapshot, current_season(), now=now) == (
        case in ("before_final", "lagging_source", "expired")
    )
    assert snapshot.payload["value"]["west"][0]["wins"] == (1 if case in ("updated", "duplicate") else 0)


@pytest.mark.asyncio
async def test_local_screen_marks_lag_and_preserves_source_retry(test_session_maker):
    now = datetime.now(timezone.utc)
    async with test_session_maker() as session:
        row = await save(session, "get_standings", table(), now - timedelta(minutes=5))
        await save(session, "get_game_box_score", final(), now - timedelta(minutes=4))
        deadline = now + timedelta(hours=1)
        session.add(SyncJob(data_key=row.data_key, operation="get_standings", arguments={"season":current_season()},
            state="failed", priority=20, attempts=3, network_attempts=3,
            created_at=now.replace(tzinfo=None), updated_at=now.replace(tzinfo=None),
            next_attempt_at=deadline.replace(tzinfo=None), last_error="SourceBackpressure"))
        await session.commit()
    local = LocalStatsProvider(session_factory=test_session_maker, notify=Mock())
    result = await local.get_standings()
    assert result.is_stale and result.west[0].wins == 0
    from bot.handlers.team import format_standings_text
    assert "может не учитывать последние матчи" in format_standings_text("West", result)
    async with test_session_maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_standings"))
        assert job.next_attempt_at == deadline.replace(tzinfo=None)


@pytest.mark.asyncio
async def test_autonomous_refresh_even_after_daily_marker_completed(test_session_maker, monkeypatch):
    now = datetime.now(timezone.utc)
    async with test_session_maker() as session:
        await save(session, "get_standings", table(), now - timedelta(minutes=5))
        await save(session, "get_game_box_score", final(), now - timedelta(minutes=4))
        from bot.schemas.sync import SnapshotInput
        await SyncRepository(session).publish(SnapshotInput(
            data_key="daily-refresh-v4:" + now.date().isoformat(), kind="scheduler",
            payload={"completed": True, "scheduled_at": now.isoformat()},
            source="internal:scheduler", source_version="3", source_family="internal",
            fetched_at=now,
        ))
    from bot.config import config
    monkeypatch.setattr(config, "finance_source", "disabled")
    local = LocalStatsProvider(session_factory=test_session_maker, notify=Mock())
    scheduler = DailyCoverageScheduler(local)
    await scheduler.tick(force=True)
    await scheduler.tick(force=True)
    async with test_session_maker() as session:
        jobs = list(await session.scalars(select(SyncJob)))
        assert len(jobs) == 5
        assert {job.operation for job in jobs} == {"get_standings", "get_league_leaders", "get_league_team_ratings", "get_active_player_stats", "get_active_player_advanced"}
        assert all(job.state == "pending" for job in jobs)


@pytest.mark.asyncio
async def test_idle_maintenance_wakes_without_reopening_source_polling():
    from bot.schemas.scoreboard import ScoreboardDTO
    from bot.services.durable_live_scheduler import DurableLiveScheduler
    from bot.services.live_daemon import LiveDaemon, LiveFSMState

    async def board(day, **kwargs):
        return ScoreboardDTO(date_str=day, fresh_until=datetime.now(timezone.utc) + timedelta(hours=1))

    local = SimpleNamespace(get_scoreboard=board, refresh=AsyncMock())
    daemon = object.__new__(LiveDaemon)
    daemon.active_watched_games = {}
    daemon.state = LiveFSMState.IDLE
    scheduler = DurableLiveScheduler(local, daemon)
    scheduler.postgame = SimpleNamespace(catch_up=AsyncMock())
    scheduler.coverage = SimpleNamespace(tick=AsyncMock())
    await scheduler.tick()
    assert scheduler.next_delay == 300
    local.refresh.assert_not_awaited()
