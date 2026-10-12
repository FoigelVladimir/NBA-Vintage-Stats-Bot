"""Source→durable storage→local DTO→UI and scheduler, including pre-FINAL data."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
import pytest
from sqlalchemy import select

from test_local_stats_provider import maker
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO, BoxScorePlayerItemDTO, ScoreboardDTO, GameScoreEntryDTO
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.cache_service import CacheService
from bot.services.durable_live_scheduler import DurableLiveScheduler
from bot.services.live_daemon import LiveDaemon
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from bot.services.source_observation import observe_response
from bot.services.sync_sources import source_handlers, validate_box
from bot.keyboards.scoreboard import get_box_score_kb, BoxScoreNavCallback
from bot.presentation.grid_formatter import format_box_score_page
from bot.services.screen_data_status import append_data_status, screen_reads
import time


def box(status="live", points=10):
    gid = "0012600001"
    return GameBoxScoreDTO(game_id=gid, game_date="2026-10-06", status=status,
        home_team=TeamBoxScoreDTO(game_id=gid, team_id=1, team_name="Home", team_tri="AAA",
            is_home=True, total_score=points, starters=[BoxScorePlayerItemDTO(
                player_id=42, player_name="Historical Player", minutes="12:00", pts=points)]),
        away_team=TeamBoxScoreDTO(game_id=gid, team_id=2, team_name="Away", team_tri="BBB",
            is_home=False, total_score=points, starters=[BoxScorePlayerItemDTO(
                player_id=43, player_name="Another Player", minutes="12:00", pts=points)]))


@pytest.mark.asyncio
async def test_final_origin_survives_retention_and_watched_entries_expire(maker):
    from zoneinfo import ZoneInfo
    day = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    local = LocalStatsProvider(session_factory=maker)
    daemon = LiveDaemon(local)
    scheduler = DurableLiveScheduler(local, daemon)
    now = datetime.now(timezone.utc)
    game = GameScoreEntryDTO(game_id="0012600001", home_team_id=1, home_team_name="Home", home_team_tri="AAA",
        away_team_id=2, away_team_name="Away", away_team_tri="BBB", status="final")
    board = ScoreboardDTO(date_str=day, games=[game])
    args = {"game_id": game.game_id}
    async with maker() as session:
        repo = SyncRepository(session)
        await repo.publish(SnapshotInput(data_key=request_key("get_scoreboard", {"game_date": day}),
            kind="get_scoreboard", payload={"value": board.model_dump(mode="json")},
            source="reference", source_family="test", source_version="1", fetched_at=now,
            fresh_until=now + timedelta(hours=1)))
        await repo.publish(SnapshotInput(data_key=request_key("get_game_box_score", args),
            kind="get_game_box_score", payload={"value": box("final").model_dump(mode="json")},
            source="reference", source_family="test", source_version="1", fetched_at=now - timedelta(hours=1),
            game_status="final"))
    daemon.active_watched_games = {"expired": time.time() - 181, "current": time.time()}
    await scheduler.tick()
    assert "expired" not in daemon.active_watched_games and "current" in daemon.active_watched_games
    async with maker() as session:
        repo = SyncRepository(session)
        origin = await repo.latest("final-origin:" + game.game_id)
        for seconds in (10, 5, 0):
            await repo.publish(SnapshotInput(data_key=request_key("get_game_box_score", args),
                kind="get_game_box_score", payload={"value": box("final").model_dump(mode="json")},
                source="reference", source_family="test", source_version="1", fetched_at=now - timedelta(seconds=seconds),
                game_status="final"))
        await repo.cleanup()
    await scheduler.tick()
    async with maker() as session:
        assert (await SyncRepository(session).latest("final-origin:" + game.game_id)).payload == origin.payload


@pytest.mark.asyncio
async def test_nightly_uses_bounded_game_window_instead_of_entire_season(maker):
    local = LocalStatsProvider(session_factory=maker)
    args = {"game_id": "0012600001"}
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(data_key=request_key("get_game_box_score", args),
            kind="get_game_box_score", payload={"value": box("final").model_dump(mode="json")},
            source="reference", source_family="test", source_version="1",
            fetched_at=datetime.now(timezone.utc) - timedelta(days=3), game_status="final"))
    await DurableLiveScheduler(local, LiveDaemon(local)).nightly()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        assert job is None
        assert not list(await session.scalars(select(SyncJob).where(SyncJob.operation == "get_player_game_batch")))
        daily = list(await session.scalars(select(SyncJob).where(SyncJob.operation == "get_scoreboard")))
        assert len(daily) == 3
        assert all(row.state == "pending" for row in daily)


class Transport:
    def __init__(self):
        self.cache = CacheService()
        self.value = box()
        self.observe = True
        self.source = "nba_cdn_boxscore"

    async def get_game_box_score(self, game_id):
        if self.observe:
            observe_response(self.source, self.value.model_dump(mode="json"))
        return self.value


@pytest.mark.asyncio
async def test_traditional_box_missing_phase_uses_matched_final_board(maker):
    gid = "0012600001"
    board = ScoreboardDTO(date_str="2026-10-05", games=[GameScoreEntryDTO(
        game_id=gid, home_team_id=1, home_team_name="Home", home_team_tri="AAA",
        away_team_id=2, away_team_name="Away", away_team_tri="BBB", status="final",
        home_score=10, away_score=10, home_periods=[2,3,3,2], away_periods=[2,3,3,2])])
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard", {"game_date":board.date_str}), kind="get_scoreboard",
            payload={"value":board.model_dump(mode="json")}, source="nba:upstream", source_family="nba",
            source_version="1", fetched_at=datetime.now(timezone.utc)))
    local = LocalStatsProvider(session_factory=maker)
    transport = Transport()  # Mirrors TraditionalV3: players/points, no reliable phase/date.
    transport.source = "nba_stats"
    await local.refresh("get_game_box_score", {"game_id":gid})
    worker = BackgroundSyncWorker(source_handlers(transport, session_factory=maker), session_factory=maker)
    assert await worker.run_once()
    actual = await local.get_game_box_score(gid)
    assert actual.status == "final" and actual.game_date == "2026-10-05"
    assert actual.home_team.periods == [2,3,3,2]
    async with maker() as session:
        snapshot = await SyncRepository(session).latest(request_key("get_game_box_score", {"game_id":gid}))
        assert snapshot.payload["phase_reference"]["snapshot_id"] > 0


@pytest.mark.asyncio
async def test_box_board_team_conflict_blocks_alignment(maker):
    from bot.services.sync_sources import align_box_with_scoreboard
    board = ScoreboardDTO(date_str="2026-10-05", games=[GameScoreEntryDTO(
        game_id="0012600001", home_team_id=99, home_team_name="Other", home_team_tri="ZZZ",
        away_team_id=2, away_team_name="Away", away_team_tri="BBB", status="final")])
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard", {"game_date":board.date_str}), kind="get_scoreboard",
            payload={"value":board.model_dump(mode="json")}, source="nba:upstream", source_family="nba",
            source_version="1", fetched_at=datetime.now(timezone.utc)))
    with pytest.raises(ValueError, match="teams conflict"):
        await align_box_with_scoreboard(box(), maker)


@pytest.mark.asyncio
async def test_scoreboard_source_uses_cdn_without_stats(maker):
    class CDN:
        cache = CacheService()

        async def fetch_scoreboard_cdn(self, game_date):
            observe_response("nba_cdn_scoreboard", {"gameDate": game_date, "games": []})
            return ScoreboardDTO(date_str=game_date, games=[])

        async def get_scoreboard(self, **kwargs):
            raise AssertionError("Stats must not run when today's CDN succeeded")

    local = LocalStatsProvider(session_factory=maker)
    await local.refresh("get_scoreboard", {"game_date": "2026-10-06"})
    assert await BackgroundSyncWorker(source_handlers(CDN()), session_factory=maker).run_once()
    assert (await local.get_scoreboard("2026-10-06")).date_str == "2026-10-06"


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong", ["team", "season", "empty", "duplicate"])
async def test_invalid_roster_is_not_published(maker, wrong):
    from bot.schemas.team import TeamRosterDTO, RosterPlayerDTO
    from bot.services.local_stats_provider import current_season

    class Roster:
        cache = CacheService()

        async def get_team_roster(self, team_id, season):
            observe_response("nba_roster", {"TEAM_ID": team_id, "SEASON": season})
            players = [RosterPlayerDTO(player_id=42, full_name="Player")]
            return TeamRosterDTO(team_id=2 if wrong == "team" else team_id,
                season="1950-51" if wrong == "season" else season, team_name="Team",
                players=[] if wrong == "empty" else players * 2 if wrong == "duplicate" else players)

    args = {"team_id": 1, "season": current_season()}
    local = LocalStatsProvider(session_factory=maker)
    await local.refresh("get_team_roster", args)
    await BackgroundSyncWorker(source_handlers(Roster()), session_factory=maker).run_once()
    async with maker() as session:
        assert await SyncRepository(session).latest(request_key("get_team_roster", args)) is None


@pytest.mark.asyncio
async def test_confirmed_daily_roster_can_replace_members_without_losing_old_snapshot(maker):
    from bot.schemas.team import TeamRosterDTO, RosterPlayerDTO
    from bot.services.local_stats_provider import current_season

    class Roster:
        cache = CacheService()
        pid = 42

        async def get_team_roster(self, team_id, season):
            observe_response("nba_roster", {"TEAM_ID": team_id, "PLAYER_ID": self.pid})
            return TeamRosterDTO(team_id=team_id, season=season, team_name="Team",
                players=[RosterPlayerDTO(player_id=self.pid, full_name="Player")])

    args = {"team_id": 1, "season": current_season()}
    local = LocalStatsProvider(session_factory=maker)
    transport = Roster()
    worker = BackgroundSyncWorker(source_handlers(transport), session_factory=maker)
    await local.refresh("get_team_roster", args)
    await worker.run_once()
    async with maker() as session:
        before = await SyncRepository(session).latest(request_key("get_team_roster", args))
    transport.pid = 43
    await local.refresh("get_team_roster", args)
    await worker.run_once()
    assert (await local.get_team_roster(**args)).players[0].player_id == 43
    async with maker() as session:
        pinned = await SyncRepository(session).latest(request_key("get_team_roster", args), before.snapshot_id)
        assert pinned.payload["value"]["players"][0]["player_id"] == 42


@pytest.mark.asyncio
async def test_live_pipeline_pinned_pages_and_refresh(maker):
    local = LocalStatsProvider(session_factory=maker)
    transport = Transport()
    worker = BackgroundSyncWorker(source_handlers(transport), session_factory=maker)
    await local.refresh("get_game_box_score", {"game_id": "0012600001"})
    assert await worker.run_once()
    before = await local.get_game_box_score("0012600001")
    assert before.status == "live" and before.home_team.all_players[0].pts == 10
    assert "H.Player" in format_box_score_page(before.home_team, page=1, per_page=5, width=28)
    kb = get_box_score_kb(before, "home", 1, 1)
    nav = BoxScoreNavCallback.unpack(kb.inline_keyboard[1][0].callback_data)
    assert nav.snapshot_id == before.snapshot_id
    refresh = BoxScoreNavCallback.unpack(kb.inline_keyboard[1][1].callback_data)
    assert refresh.snapshot_id == 0 and refresh.action == "refresh"
    transport.value = box("final", 20)
    await local.refresh("get_game_box_score", {"game_id": "0012600001"})
    assert not await worker.run_once()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        job.next_attempt_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await session.commit()
    assert await worker.run_once()
    pinned = await local.get_game_box_score("0012600001", snapshot_id=before.snapshot_id)
    latest = await local.get_game_box_score("0012600001")
    # A button from an old LIVE page follows its newest accepted publication,
    # including FINAL; freezing it would bring back the stale live score.
    assert pinned.status == latest.status == "final"
    assert pinned.snapshot_id == latest.snapshot_id
    assert pinned.home_team.total_score == latest.home_team.total_score == 20


@pytest.mark.asyncio
async def test_source_fallback_cannot_stamp_old_data_fresh(maker):
    local = LocalStatsProvider(session_factory=maker)
    transport = Transport()
    worker = BackgroundSyncWorker(source_handlers(transport), session_factory=maker)
    args = {"game_id": "0012600001"}
    await local.refresh("get_game_box_score", args)
    await worker.run_once()
    before = await local.get_game_box_score(args["game_id"])
    transport.observe = False
    await local.refresh("get_game_box_score", args)
    assert not await worker.run_once()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        job.next_attempt_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await session.commit()
    assert await worker.run_once()
    assert (await local.get_game_box_score(args["game_id"])).snapshot_id == before.snapshot_id
    async with maker() as session:
        job = await session.scalar(select(SyncJob))
        assert job.state == "pending" and job.last_error == "StatsServiceUnavailableError"


@pytest.mark.asyncio
async def test_unwatched_live_games_enqueue_background_boxscore(maker):
    from zoneinfo import ZoneInfo
    day = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    game = GameScoreEntryDTO(game_id="0012600001", home_team_id=1, home_team_name="Home", home_team_tri="AAA",
        away_team_id=2, away_team_name="Away", away_team_tri="BBB", status="live")
    board = ScoreboardDTO(date_str=day, games=[game])
    now = datetime.now(timezone.utc)
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(data_key=request_key("get_scoreboard", {"game_date": day}),
            kind="get_scoreboard", payload={"value": board.model_dump(mode="json")},
            source="reference", source_family="test", source_version="1", fetched_at=now,
            fresh_until=now + timedelta(seconds=60)))
    local = LocalStatsProvider(session_factory=maker)
    daemon = LiveDaemon(local)
    await DurableLiveScheduler(local, daemon).tick()
    async with maker() as session:
        jobs = list(await session.scalars(select(SyncJob)))
        boxes = [j for j in jobs if j.operation == "get_game_box_score"]
        assert len(boxes) == 1 and boxes[0].arguments == {"game_id": game.game_id}
        assert boxes[0].priority == 90
    assert daemon.active_watched_games == {}


def test_bad_quarter_totals_and_legacy_callback():
    bad = box("final")
    bad = bad.model_copy(update={"home_team": bad.home_team.model_copy(update={"periods": [4, 4, 4, 4]})})
    with pytest.raises(ValueError, match="quarter"):
        validate_box(bad)
    old = BoxScoreNavCallback.unpack("boxscore:0012600001:home:1")
    assert old.game_id == "0012600001" and old.snapshot_id == 0


def test_status_never_invents_observation_time():
    from bot.services.screen_data_status import note_read
    token = screen_reads.set(())
    try:
        note_read(unavailable=True,queued=True)
        text = append_data_status("Статистика")
        assert text == "Статистика"  # No observation means no invented timestamp.
        assert screen_reads.get()[0][3] is True  # Scheduling evidence is retained internally.
    finally:
        screen_reads.reset(token)
