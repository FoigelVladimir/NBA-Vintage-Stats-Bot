"""Night failure regressions on isolated SQLite and mocked transports."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from test_durable_sync_storage import storage
from bot.database.models import DataSnapshot, LivePlayerGame, LivePlayerSeason, Player, SyncJob, TeamSeasonAppearance
from bot.database.repositories.sync import SyncRepository
from bot.schemas.scoreboard import (BoxScorePlayerItemDTO, GameBoxScoreDTO,
    GameScoreEntryDTO, ScoreboardDTO, TeamBoxScoreDTO)
from bot.schemas.sync import SnapshotInput
from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
from bot.services.durable_live_scheduler import DurableLiveScheduler
from bot.services.live_daemon import LiveDaemon, LiveFSMState
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from bot.services.refresh_cooldown import RefreshCooldown
from bot.services.sync_sources import observed_fields, validate_standings_snapshot
from bot.services.live_cdn import fetch_json as http_fetch_json


def game(status="live", gid="0022600001"):
    return GameScoreEntryDTO(game_id=gid, home_team_id=1, home_team_name="Home", home_team_tri="AAA",
        away_team_id=2, away_team_name="Away", away_team_tri="BBB", status=status)


def protocol(gid="0022600001", pts=10, phase="final", minutes="12:00"):
    def team(pid, home):
        return TeamBoxScoreDTO(game_id=gid, team_id=pid, team_name="Team", team_tri="AAA",
            is_home=home, total_score=pts, all_players=[BoxScorePlayerItemDTO(
                player_id=pid, player_name="Player", pts=pts, reb=3, ast=2, minutes=minutes,
                fgm=3, fga=8, fg3m=1, fg3a=2, ftm=3, fta=3)])
    return GameBoxScoreDTO(game_id=gid, game_date="2026-10-07", status=phase,
                           home_team=team(1, True), away_team=team(2, False))


def observation(value, operation="get_game_box_score", offset=0):
    args = {"game_id": value.game_id} if operation == "get_game_box_score" else {"game_date": value.date_str}
    body = value.model_dump(mode="json")
    return SnapshotInput(data_key=request_key(operation, args), kind=operation,
        payload={"value": body}, source="test", source_version="1", source_family="test",
        fetched_at=datetime.now(timezone.utc) + timedelta(seconds=offset),
        coverage_status="complete", game_status=value.status if operation == "get_game_box_score" else None,
        known_fields=observed_fields(body))


@pytest.mark.asyncio
async def test_corrected_final_is_atomic_idempotent_and_archive_safe(storage):
    async with storage() as session:
        session.add_all([Player(id=1, full_name="Active", first_name="Active", last_name="Player", is_active=True),
                         Player(id=2, full_name="Retired", first_name="Retired", last_name="Player", is_active=False)])
        await session.commit()
        repo = SyncRepository(session)
        for offset, points in enumerate((10, 10, 13)):
            assert (await repo.publish(observation(protocol(pts=points), offset=offset)))[1]
        assert await session.scalar(select(func.count()).select_from(LivePlayerGame)) == 2
        aggregate = await session.get(LivePlayerSeason, (1, "2026-27", "Regular Season"))
        assert aggregate.totals["gp"] == 1 and aggregate.totals["pts"] == 13
        assert (await session.get(Player, 2)).is_active is False
        retired = await session.get(LivePlayerSeason, (2, "2026-27", "Regular Season"))
        assert retired.totals["gp"] == 1 and retired.totals["pts"] == 13


@pytest.mark.asyncio
@pytest.mark.parametrize("gid,phase,minutes", [
    ("0012600001", "final", "12:00"), ("0022600001", "live", "12:00"),
    ("0052600001", "final", "12:00"), ("0022600001", "final", "0:00"),
    ("0022600001", "final", "DNP")])
async def test_nonqualifying_protocols_do_not_change_totals(storage, gid, phase, minutes):
    async with storage() as session:
        session.add(Player(id=1, full_name="Active", first_name="Active", last_name="Player", is_active=True))
        await session.commit()
        await SyncRepository(session).publish(observation(protocol(gid=gid, phase=phase, minutes=minutes)))
        assert await session.scalar(select(func.count()).select_from(LivePlayerGame)) == 0


@pytest.mark.asyncio
async def test_invalid_ingestion_rolls_back_snapshot(storage):
    async with storage() as session:
        session.add(Player(id=1, full_name="Active", first_name="Active", last_name="Player", is_active=True))
        await session.commit()
        box = protocol()
        player = box.home_team.all_players[0].model_copy(update={"fgm": 9})
        box = box.model_copy(update={"home_team": box.home_team.model_copy(
            update={"all_players": [player], "starters": [], "bench": []})})
        with pytest.raises(ValueError, match="made shots"):
            await SyncRepository(session).publish(observation(box))
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 0
        assert await session.scalar(select(func.count()).select_from(LivePlayerGame)) == 0


@pytest.mark.asyncio
async def test_competitions_are_not_mixed(storage):
    async with storage() as session:
        session.add(Player(id=1, full_name="Active", first_name="Active", last_name="Player", is_active=True))
        await session.commit()
        for gid in ("0022600001", "0042600001"):
            await SyncRepository(session).publish(observation(protocol(gid=gid)))
        rows = list(await session.scalars(select(LivePlayerSeason)))
        assert {row.competition for row in rows} == {"Regular Season", "Playoffs"}
        assert all(row.totals["gp"] == 1 for row in rows)


@pytest.mark.asyncio
async def test_failed_live_job_recovers_only_after_backoff(storage):
    args = {"game_id": "0012600033"}
    key = request_key("get_game_box_score", args)
    now = datetime.now(timezone.utc)
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue(key, "get_game_box_score", args)
        job = await repo.claim("test")
        await repo.finish(job, error_code="SourceBackpressure", max_attempts=1, retry_seconds=3600)
        await repo.enqueue(key, "get_game_box_score", args, retry_failed=True, respect_retry_at=True)
        assert await repo.claim("test") is None
        await repo.enqueue(key, "get_game_box_score", args, at=now + timedelta(hours=2),
                           retry_failed=True, respect_retry_at=True)
        assert await repo.claim("test", at=now + timedelta(hours=2)) is not None


@pytest.mark.asyncio
async def test_stats_to_cdn_presentation_loss_does_not_freeze_board(storage):
    date = "2026-10-07"
    old = game("scheduled").model_copy(update={"arena": "Arena", "series_note": "Note",
                                              "home_periods": [0, 0, 0, 0], "away_periods": [0, 0, 0, 0]})
    new = game("live").model_copy(update={"home_score": 3, "away_score": 2})
    async with storage() as session:
        repo = SyncRepository(session)
        assert (await repo.publish(observation(ScoreboardDTO(date_str=date, games=[old]), "get_scoreboard")))[1]
        assert (await repo.publish(observation(ScoreboardDTO(date_str=date, games=[new]), "get_scoreboard", offset=1)))[1]
        result = await repo.publish(observation(ScoreboardDTO(date_str=date, games=[game("scheduled")]), "get_scoreboard", offset=2))
        assert not result[1]


@pytest.mark.asyncio
async def test_confirmed_quarters_cannot_disappear(storage):
    old = game().model_copy(update={"home_periods": [10], "away_periods": [8]})
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.publish(observation(ScoreboardDTO(date_str="2026-10-07", games=[old]), "get_scoreboard"))
        assert (await repo.publish(observation(ScoreboardDTO(date_str="2026-10-07", games=[game()]), "get_scoreboard", offset=1)))[2] == "lost_known_fields"


@pytest.mark.asyncio
async def test_scheduler_polls_all_live_games_and_prioritizes_watchers(storage):
    day = datetime.now(ZoneInfo("America/New_York")).date()
    local = LocalStatsProvider(session_factory=storage)
    async with storage() as session:
        for date in (day.isoformat(), (day - timedelta(days=1)).isoformat()):
            await SyncRepository(session).publish(observation(ScoreboardDTO(date_str=date,
                games=[game()] if date == day.isoformat() else []), "get_scoreboard"))
    daemon = LiveDaemon(local)
    scheduler = DurableLiveScheduler(local, daemon)
    await scheduler.tick()
    async with storage() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        assert job is not None and job.priority == 90
    daemon.mark_game_watched("0022600001")
    await scheduler.tick()
    async with storage() as session:
        jobs = list(await session.scalars(select(SyncJob).where(SyncJob.operation == "get_game_box_score")))
        assert len(jobs) == 1 and jobs[0].priority == 100
    assert scheduler.next_delay == 30


@pytest.mark.asyncio
async def test_delayed_batch_survives_scheduler_restart(storage):
    local = LocalStatsProvider(session_factory=storage)
    scheduler = DurableLiveScheduler(local, LiveDaemon(local))
    recent_day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    await scheduler.schedule_daily_batch(recent_day)
    await DurableLiveScheduler(local, LiveDaemon(local)).schedule_daily_batch(recent_day)
    async with storage() as session:
        repo = SyncRepository(session)
        assert await repo.claim("test") is None
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == 3
        job = await repo.claim("test", at=datetime.now(timezone.utc) + timedelta(minutes=16))
        assert job.operation == "get_scoreboard"


def standings():
    def rows(start, conference):
        return [TeamStandingEntryDTO(team_id=start+i, team_name="Team", abbreviation="AAA",
            conference=conference, rank=i+1, wins=1, losses=1, win_pct=.5) for i in range(15)]
    return LeagueStandingsDTO(season="2026-27", east=rows(1610612737, "East"), west=rows(1610612752, "West"))


@pytest.mark.parametrize("fault", ["size", "duplicate", "balance", "season", "percentage", "conference"])
def test_standings_guard_rejects_corrupt_batches(fault):
    value = standings()
    if fault == "size":
        value = value.model_copy(update={"east": value.east[:-1]})
    elif fault == "season":
        value = value.model_copy(update={"season": "2025-26"})
    else:
        changes = {"duplicate": {"team_id": 1610612752}, "balance": {"wins": 2, "win_pct": 2/3},
                   "percentage": {"win_pct": .8}, "conference": {"conference": "West"}}[fault]
        value = value.model_copy(update={"east": [value.east[0].model_copy(update=changes), *value.east[1:]]})
    with pytest.raises(ValueError):
        validate_standings_snapshot(value, "2026-27")


def test_valid_standings_and_refresh_budget(monkeypatch):
    validate_standings_snapshot(standings(), "2026-27")
    clock = [0]
    monkeypatch.setattr("bot.services.refresh_cooldown.time.monotonic", lambda: clock[0])
    cooldown = RefreshCooldown()
    assert cooldown.allow(1, "board")
    assert not cooldown.allow(1, "board")
    assert cooldown.allow(2, "board")
    clock[0] = 10
    assert cooldown.allow(1, "board")


def test_new_fsm_and_moscow_cron():
    daemon = LiveDaemon()
    assert [daemon.get_poll_interval(s) for s in LiveFSMState] == [3600, 60, 30, 60]
    assert daemon.seconds_until_nightly_audit(datetime(2026, 10, 8, 4, 29, tzinfo=timezone.utc)) == 60


@pytest.mark.asyncio
async def test_previous_et_board_uses_actual_cdn_date(monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()
    day = datetime.now(ZoneInfo("America/New_York")).date()
    previous = (day - timedelta(days=1)).isoformat()
    async def fetch():
        adapter._cdn_board_date = previous
        return {}
    monkeypatch.setattr(adapter, "_fetch_cdn_live_scoreboard", fetch)
    assert (await adapter.fetch_scoreboard_cdn(previous)).date_str == previous
    assert await adapter.fetch_scoreboard_cdn(day.isoformat()) is None


@pytest.mark.asyncio
async def test_cdn_async_callable_does_not_use_worker_threads(monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()
    monkeypatch.setattr(asyncio, "to_thread", lambda *a: pytest.fail("CDN occupied a thread"))
    assert await adapter._execute_cdn(AsyncMock(return_value={"scoreboard": {}})) == {"scoreboard": {}}


@pytest.mark.asyncio
async def test_qualified_leaders_request_and_invalid_percent(monkeypatch):
    from bot.services.league_leaders import LeagueLeadersService, leagueleaders
    calls = []
    def endpoint(**kwargs):
        calls.append(kwargs)
        category = kwargs["stat_category_abbreviation"]
        return SimpleNamespace(get_dict=lambda: {"resultSets": [{"name": "LeagueLeaders",
            "headers": ["PLAYER_ID", "PLAYER", "GP", category],
            "rowSet": [[1, "Qualified", 5, .5 if category.endswith("PCT") else 20]]}]})
    monkeypatch.setattr(leagueleaders, "LeagueLeaders", endpoint)
    async def execute(fetch):
        return fetch()
    result = await LeagueLeadersService(SimpleNamespace(_execute_with_resilience=execute, _proxy=None)).get("2026-27")
    assert len(calls) == 5 and all(c["scope"] == "S" for c in calls)
    assert result.categories["FG_PCT"][0].value == .5


@pytest.mark.asyncio
async def test_cdn_failure_queues_stats_outside_live_lane(storage):
    from bot.services.cache_service import CacheService
    from bot.services.sync_sources import source_handlers
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    transport = SimpleNamespace(cache=CacheService(), fetch_scoreboard_cdn=AsyncMock(return_value=None),
                                get_scoreboard=AsyncMock(side_effect=AssertionError("Stats blocked live lane")))
    args = {"game_date": "2026-10-07"}
    with pytest.raises(StatsServiceUnavailableError):
        await source_handlers(transport, session_factory=storage)["get_scoreboard"](args)
    transport.get_scoreboard.assert_not_awaited()
    async with storage() as session:
        job = await SyncRepository(session).claim("live", operations=frozenset({"get_scoreboard", "get_game_box_score"}))
        assert job is None
        job = await SyncRepository(session).claim("batch")
        assert job.operation == "get_scoreboard_fallback"


@pytest.mark.asyncio
async def test_official_batch_publishes_only_active_players(storage):
    from bot.schemas.stats import PlayerSeasonStatsDTO
    from bot.services.local_stats_provider import current_season
    season = current_season()
    async with storage() as session:
        session.add_all([Player(id=1, full_name="Active", first_name="Active", last_name="Player", is_active=True),
                         Player(id=2, full_name="Retired", first_name="Retired", last_name="Player", is_active=False)])
        await session.commit()
        args = {"season": season}
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_active_player_stats", args), kind="get_active_player_stats",
            payload={"value": {str(pid): PlayerSeasonStatsDTO(season=season, gp=1, pts_per_game=10).model_dump(mode="json")
                               for pid in (1, 2)}}, source="test", source_version="1", source_family="test",
            fetched_at=datetime.now(timezone.utc), fresh_until=datetime.now(timezone.utc) + timedelta(hours=18)))
        assert await SyncRepository(session).latest(request_key("get_current_season_stats", {"player_id": 1}))
        assert await SyncRepository(session).latest(request_key("get_current_season_stats", {"player_id": 2})) is None


@pytest.mark.asyncio
async def test_jordan_and_curry_history_unchanged_by_live_ingestion(storage):
    async with storage() as session:
        for pid, active in ((893, False), (201939, True)):
            session.add(Player(id=pid, full_name="Archive player", first_name="Archive", last_name="Player",
                               is_active=active, gp_career=100, pts_career=2000))
            session.add(TeamSeasonAppearance(season="1995-96", season_type="Regular Season", team_id=1,
                team_name="Archive team", team_tri="AAA", player_id=pid, player_name="Archive player",
                games_played=82, points=1000, source="test", source_version="1",
                fetched_at=datetime.now(timezone.utc), coverage_status="complete"))
        await session.commit()
        box = protocol()
        def team(side, pid):
            value = getattr(box, side)
            player = value.all_players[0].model_copy(update={"player_id": pid})
            return value.model_copy(update={"all_players": [player], "starters": [], "bench": []})
        box = box.model_copy(update={"home_team": team("home_team", 201939), "away_team": team("away_team", 893)})
        await SyncRepository(session).publish(observation(box))
        rows = list(await session.scalars(select(TeamSeasonAppearance)))
        assert len(rows) == 2 and all(row.games_played == 82 and row.points == 1000 for row in rows)
        assert [(await session.get(Player, pid)).gp_career for pid in (893, 201939)] == [100, 100]
        assert (await session.get(LivePlayerSeason, (893, "2026-27", "Regular Season"))).totals["gp"] == 1
        assert await SyncRepository(session).latest(request_key("get_current_season_stats", {"player_id": 893})) is None
        assert (await session.get(LivePlayerSeason, (201939, "2026-27", "Regular Season"))).totals["gp"] == 1


@pytest.mark.asyncio
async def test_cdn_date_mismatch_is_not_relabelled(storage):
    from bot.services.sync_sources import align_box_with_scoreboard
    async with storage() as session:
        await SyncRepository(session).publish(observation(
            ScoreboardDTO(date_str="2026-10-06", games=[game("final")]), "get_scoreboard"))
    with pytest.raises(ValueError, match="CDN game date"):
        await align_box_with_scoreboard(protocol(), storage, source_date_verified=True)


@pytest.mark.asyncio
async def test_standings_raw_season_mismatch_is_rejected(monkeypatch):
    from bot.services.nba_api_adapter import NBAApiAdapter
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    from bot.services.local_stats_provider import current_season
    adapter = NBAApiAdapter()
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={"resultSets": [{
        "name": "Standings", "headers": ["SeasonID", "TeamID", "Conference"],
        "rowSet": [["21990", 1610612738, "East"]]}]}))
    with pytest.raises(StatsServiceUnavailableError, match="standings"):
        await adapter.get_standings(current_season())


@pytest.mark.asyncio
@pytest.mark.parametrize("code", [200, 403, 404])
async def test_async_http_budget_and_safe_error_logging(monkeypatch, caplog, code):
    import aiohttp
    from bot.services.source_policy import SourceBackpressure
    class Response:
        status = code
        headers = {}
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        def raise_for_status(self):
            if code == 404:
                raise RuntimeError("secret-proxy-password")
        async def json(self, **kwargs):
            raise ValueError("secret-proxy-password")
    class Session:
        def __init__(self, *, timeout):
            assert timeout.total == 5
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        def get(self, *args, **kwargs):
            return Response()
    monkeypatch.setattr(aiohttp, "ClientSession", Session)
    error = SourceBackpressure if code == 403 else RuntimeError if code == 404 else ValueError
    with pytest.raises(error):
        await http_fetch_json("https://cdn.nba.com/static/json/liveData/boxscore/boxscore_0012600033.json")
    assert f"status={code}" in caplog.text and "secret-proxy-password" not in caplog.text
