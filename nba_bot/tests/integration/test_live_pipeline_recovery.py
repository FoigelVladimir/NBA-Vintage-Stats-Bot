"""Live recovery contracts on temporary SQLite and a closed transport/UI boundary."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import Mock
from dataclasses import FrozenInstanceError

import pytest
from sqlalchemy import select, text, func

from test_durable_sync_storage import storage
from test_local_sync_pipeline import box
from bot.database.models import SyncJob, DataSnapshot, Team
from bot.database.repositories.sync import SyncRepository
from bot.keyboards.scoreboard import BoxScoreNavCallback
from bot.schemas.scoreboard import ScoreboardDTO, GameScoreEntryDTO
from bot.schemas.sync import SnapshotInput
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.cache_service import CacheService
from bot.services.local_stats_provider import LocalStatsProvider, request_key
from bot.services.screen_data_status import append_data_status, screen_reads, note_read
from bot.services.source_observation import observe_response
from bot.services.source_policy import SourceBackpressure
from bot.services.sync_sources import source_handlers


class LiveTransport:
    """Network-free CDN miss followed by an observable Stats response."""

    def __init__(self, error=None):
        self.cache = CacheService()
        self.error = error
        self.stats_calls = 0

    async def fetch_scoreboard_cdn(self, game_date):
        if self.error:
            raise self.error
        return None

    async def get_scoreboard(self, game_date):
        self.stats_calls += 1
        observe_response("nba_stats", {"date": game_date, "score": 50})
        return ScoreboardDTO(date_str=game_date, games=[GameScoreEntryDTO(
            game_id="0012600001", home_team_id=1, home_team_name="Home", home_team_tri="AAA",
            away_team_id=2, away_team_name="Away", away_team_tri="BBB", status="live",
            home_score=50, away_score=57)])


@pytest.mark.asyncio
@pytest.mark.parametrize("status,delay", [(None, None), (403, 3600), (429, 120)])
async def test_cdn_failure_enqueues_urgent_fallback_without_bypassing_backpressure(storage, status, delay):
    args = {"game_date": "2026-10-07"}
    transport = LiveTransport(SourceBackpressure(status, delay) if status else None)
    local = LocalStatsProvider(session_factory=storage)
    await local.refresh("get_scoreboard", args, priority=100)
    worker = BackgroundSyncWorker(source_handlers(transport, session_factory=storage), session_factory=storage)
    started = datetime.now(timezone.utc)
    assert await worker.run_once()
    assert transport.stats_calls == 0
    async with storage() as session:
        fallback = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_scoreboard_fallback"))
        assert fallback is not None, "CDN backpressure must still schedule independent Stats fallback"
        assert fallback.priority == 100
        if status:
            cdn = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_scoreboard"))
            assert cdn.next_attempt_at.replace(tzinfo=timezone.utc) >= started + timedelta(seconds=delay - 1)
    assert await worker.run_once()
    result = await local.get_scoreboard(args["game_date"])
    assert result.games[0].home_score == 50
    assert transport.stats_calls == 1


@pytest.mark.asyncio
async def test_fallback_retry_deadline_survives_repeated_cdn_reads(storage):
    args = {"game_date": "2026-10-07"}
    key = request_key("get_scoreboard_fallback", args)
    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue(key, "get_scoreboard_fallback", args, priority=100)
        job = await repo.claim("test-owner")
        await repo.finish(job, error_code="SourceBackpressure", retry_seconds=3600, max_attempts=1)
        original = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
        deadline = original.next_attempt_at
    transport = LiveTransport()
    handler = source_handlers(transport, session_factory=storage)["get_scoreboard"]
    from bot.services.base_stats_provider import StatsServiceUnavailableError
    for _ in range(3):
        with pytest.raises(StatsServiceUnavailableError):
            await handler(args)
    async with storage() as session:
        actual = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
        assert actual.state == "failed"
        assert actual.next_attempt_at == deadline
    assert transport.stats_calls == 0


@pytest.mark.asyncio
async def test_worker_to_local_box_handler_displays_one_honest_stale_notice(storage, monkeypatch):
    from bot.handlers import scoreboard as handlers

    class BoxTransport:
        cache = CacheService()

        async def get_game_box_score(self, game_id):
            value = box()
            observe_response("nba_stats", value.model_dump(mode="json"))
            return value

    local = LocalStatsProvider(session_factory=storage)
    args = {"game_id": "0012600001"}
    await local.refresh("get_game_box_score", args, priority=100)
    worker = BackgroundSyncWorker(source_handlers(BoxTransport(), session_factory=storage), session_factory=storage)
    assert await worker.run_once()
    async with storage() as session:
        snapshot = await SyncRepository(session).latest(request_key("get_game_box_score", args))
        row = await session.scalar(select(DataSnapshot).where(DataSnapshot.id == snapshot.snapshot_id))
        row.fetched_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        row.fresh_until = datetime.now(timezone.utc) - timedelta(seconds=1)
        fetched_at = row.fetched_at
        await session.commit()

    monkeypatch.setattr(handlers, "stats_provider", local)
    monkeypatch.setattr(handlers, "live_screen_updates", SimpleNamespace(register=Mock()))
    rendered = AsyncMock()
    monkeypatch.setattr(handlers, "safe_edit_content", rendered)
    callback = SimpleNamespace(answer=AsyncMock(), from_user=SimpleNamespace(id=9001),
                               message=SimpleNamespace(chat=SimpleNamespace(id=9001), message_id=20, photo=[]))
    token = screen_reads.set(())
    try:
        await handlers.callback_scoreboard_box_score(callback, BoxScoreNavCallback(
            game_id=args["game_id"], team_side="home", page=1))
        text = rendered.await_args.kwargs.get("text") or rendered.await_args.args[1]
        final_text = append_data_status(text)
    finally:
        screen_reads.reset(token)
    assert "<pre>" in final_text and "Home (AAA)" in final_text
    assert "Состав: 1" in final_text
    assert final_text.count("Получено от источника: ") == 1
    assert "Данные устарели" not in final_text
    assert "МСК" in final_text
    assert final_text.lower().count("в очереди") == 1
    assert fetched_at.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК") in final_text


@pytest.mark.asyncio
async def test_scoreboard_live_header_uses_source_timestamp_not_render_time(storage, monkeypatch):
    from bot.handlers import scoreboard as handlers

    args = {"game_date": "2026-10-07"}
    fetched_at = datetime(2026, 10, 8, 3, 21, tzinfo=timezone.utc)
    value = await LiveTransport().get_scoreboard(args["game_date"])
    async with storage() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard", args), kind="get_scoreboard",
            payload={"value": value.model_dump(mode="json")}, source="test", source_family="test",
            source_version="1", fetched_at=fetched_at))
    monkeypatch.setattr(handlers, "stats_provider", LocalStatsProvider(session_factory=storage))
    monkeypatch.setattr(handlers, "live_screen_updates", SimpleNamespace(register=Mock()))
    sent = SimpleNamespace(chat=SimpleNamespace(id=9002), message_id=20)
    message = SimpleNamespace(text="/scoreboard 2026-10-07", answer=AsyncMock(return_value=sent))
    token = screen_reads.set(())
    try:
        await handlers.cmd_scoreboard(message)
    finally:
        screen_reads.reset(token)
    assert "06:21" in message.answer.await_args.args[0]


def test_unavailable_and_stale_reads_share_one_queue_notice():
    token = screen_reads.set(())
    try:
        note_read(stale=True, queued=True)
        note_read(unavailable=True, queued=True)
        text = append_data_status("Protocol")
    finally:
        screen_reads.reset(token)
    assert text.lower().count("в очереди") == 1


@pytest.mark.parametrize("state,expected", [("running", "выполняется"), ("backoff", "через"),
                                            ("failed", "не удалась")])
def test_refresh_state_reports_real_work_and_backoff(state, expected):
    token = screen_reads.set(())
    try:
        note_read(stale=True, refresh_state=state,
                  next_retry_at=datetime.now(timezone.utc) + timedelta(minutes=1))
        text = append_data_status("Protocol")
    finally:
        screen_reads.reset(token)
    assert expected in text
    assert "в очереди" not in text


def test_raw_v3_fetch_preserves_nullable_payload_without_sdk_conversion(monkeypatch):
    from bot.services import raw_boxscore

    body = {"boxScoreTraditional": {"gameId": "0012600001", "homeTeam": None}}
    send = Mock(return_value=SimpleNamespace(get_dict=Mock(return_value=body)))
    monkeypatch.setattr(raw_boxscore, "NBAStatsHTTP", lambda: SimpleNamespace(send_api_request=send))
    result = raw_boxscore.RawBoxScoreClient().fetch(
        "0012600001", headers={"X-Test": "value"}, proxy="http://proxy.invalid", timeout=7)
    assert result is body
    assert send.call_args.kwargs["endpoint"] == "boxscoretraditionalv3"
    assert send.call_args.kwargs["proxy"] == "http://proxy.invalid"
    assert send.call_args.kwargs["timeout"] == 7
    with pytest.raises(raw_boxscore.BoxScoreResponseError, match="team identity"):
        raw_boxscore.RawBoxScoreClient.game(result, "0012600001")


@pytest.mark.parametrize("failure", ["root", "identity", "empty_players", "null_active_stats"])
def test_raw_v3_incomplete_payload_is_classified_before_publication(failure):
    from bot.services.raw_boxscore import RawBoxScoreClient, BoxScoreResponseError

    def team(team_id):
        return {"teamId": team_id, "players": [{"personId": team_id, "statistics": {
            "points": 0, "reboundsTotal": 0, "assists": 0, "minutes": "PT01M00S"}}]}

    game = {"gameId": "0012600001", "homeTeam": team(1), "awayTeam": team(2)}
    body = {"boxScoreTraditional": game}
    if failure == "root":
        body["boxScoreTraditional"] = None
    elif failure == "identity":
        game["gameId"] = "0012600099"
    elif failure == "empty_players":
        game["awayTeam"]["players"] = []
    else:
        game["homeTeam"]["players"][0]["statistics"] = None
    with pytest.raises(BoxScoreResponseError):
        RawBoxScoreClient.game(body, "0012600001")


def test_nullable_dnp_statistics_are_allowed_but_active_null_is_not():
    from bot.services.raw_boxscore import RawBoxScoreClient

    home = {"teamId": 1, "players": [{"personId": 1, "played": "0", "statistics": None}]}
    away = {"teamId": 2, "players": [{"personId": 2, "notPlayingReason": "Injury", "statistics": None}]}
    game = {"gameId": "0012600001", "homeTeam": home, "awayTeam": away}
    assert RawBoxScoreClient.game({"boxScoreTraditional": game}, "0012600001") is game


@pytest.mark.parametrize("seconds", [5, 10, 60])
def test_live_polling_budget_can_be_configured_and_is_immutable(seconds):
    from bot.services.live_policy import LivePollingPolicy

    policy = LivePollingPolicy(scoreboard_seconds=seconds, boxscore_seconds=seconds)
    assert policy.scoreboard_seconds == seconds
    with pytest.raises(FrozenInstanceError):
        policy.boxscore_seconds = 3


@pytest.mark.parametrize("seconds", [0, 4, 61])
def test_live_polling_budget_rejects_unbounded_frequency(seconds):
    from bot.services.live_policy import LivePollingPolicy

    with pytest.raises(ValueError):
        LivePollingPolicy(scoreboard_seconds=seconds)


def test_preseason_zero_record_does_not_claim_meaningful_rank():
    from bot.handlers.team import format_team_card_text

    text = format_team_card_text("Golden State Warriors", "GSW", "west", "Pacific",
                                 rank=1, wins=0, losses=0, team_id=1610612744)
    assert "#1" not in text
    assert "регуляр" in text.lower()
    assert "Pacific" in text


@pytest.mark.asyncio
async def test_reserved_cdn_lane_progresses_while_fallback_is_blocked(storage):
    """A slow Stats request must not occupy the reserved scoreboard worker."""
    from bot.services.live_policy import CDN_OPERATIONS, FALLBACK_OPERATIONS

    entered = asyncio.Event()
    release = asyncio.Event()
    completed = []
    args = {"game_date": "2026-10-07"}

    async def fallback(arguments):
        entered.set()
        await release.wait()
        return snapshot("get_scoreboard", arguments)

    def snapshot(operation, arguments):
        return SnapshotInput(data_key=request_key(operation, arguments), kind=operation,
            payload={"value": {"date_str": arguments["game_date"], "games": []}},
            source="test", source_family="test", source_version="1",
            fetched_at=datetime.now(timezone.utc))

    async def cdn(arguments):
        completed.append("cdn")
        return snapshot("get_scoreboard", arguments)

    async with storage() as session:
        repo = SyncRepository(session)
        await repo.enqueue(request_key("get_scoreboard_fallback", args), "get_scoreboard_fallback", args, priority=100)
        await repo.enqueue(request_key("get_scoreboard", args), "get_scoreboard", args, priority=100)
    worker = BackgroundSyncWorker({"get_scoreboard": cdn, "get_scoreboard_fallback": fallback},
        session_factory=storage, concurrency=3, live_operations=CDN_OPERATIONS,
        fallback_operations=FALLBACK_OPERATIONS)
    running = asyncio.create_task(worker.run_once("2"))
    try:
        await asyncio.wait_for(entered.wait(), 2)
        assert not await worker.run_once("0"), "General lane must not steal dedicated live jobs"
        assert await asyncio.wait_for(worker.run_once("1"), 2)
        assert completed == ["cdn"]
        assert not running.done()
    finally:
        release.set()
        await asyncio.wait_for(running, 2)


def test_daemon_uses_configured_live_poll_budget(monkeypatch):
    from bot.config import config
    from bot.services.live_daemon import LiveDaemon, LiveFSMState

    monkeypatch.setattr(config, "live_scoreboard_seconds", 7)
    monkeypatch.setattr(config, "live_boxscore_seconds", 9)
    assert LiveDaemon().get_poll_interval(LiveFSMState.LIVE_ACTION) == 7


@pytest.mark.asyncio
async def test_v3_parser_handles_nullable_team_statistics_using_observed_player_points():
    from bot.services.nba_api_adapter import NBAApiAdapter

    def team(team_id, pid):
        return {"teamId": team_id, "teamName": "Team", "teamTricode": "AAA",
            "statistics": None, "players": [{"personId": pid, "firstName": "Known",
                "familyName": "Player", "played": "1", "statistics": {
                    "minutes": "PT12M00S", "points": 13, "reboundsTotal": 2, "assists": 1}}]}

    game = {"gameId": "0012600001", "gameStatus": 2, "gameEt": "2026-10-07T19:00:00-04:00",
            "homeTeam": team(1610612744, 42), "awayTeam": team(1610612757, 43)}
    adapter = NBAApiAdapter.__new__(NBAApiAdapter)
    result = await adapter._parse_cdn_or_v3_boxscore_data(game, game["gameId"])
    assert result is not None
    assert result.home_team.total_score == 13
    assert result.away_team.total_score == 13
    assert result.home_team.all_players[0].pts == 13


@pytest.mark.asyncio
async def test_empty_live_protocol_does_not_publish_a_fresh_success(storage):
    class EmptyProtocolTransport:
        cache = CacheService()

        async def get_game_box_score(self, game_id):
            value = box()
            value.home_team.starters.clear()
            value.home_team.bench.clear()
            value.home_team.all_players.clear()
            value.away_team.starters.clear()
            value.away_team.bench.clear()
            value.away_team.all_players.clear()
            observe_response("nba_stats", value.model_dump(mode="json"))
            return value

    args = {"game_id": "0012600001"}
    local = LocalStatsProvider(session_factory=storage)
    await local.refresh("get_game_box_score", args, priority=100)
    worker = BackgroundSyncWorker(source_handlers(EmptyProtocolTransport(), session_factory=storage), session_factory=storage)
    assert await worker.run_once()
    async with storage() as session:
        assert await SyncRepository(session).latest(request_key("get_game_box_score", args)) is None
        job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
        assert job.last_error is not None


@pytest.mark.parametrize("field", ["points", "reboundsTotal", "assists", "minutes"])
@pytest.mark.parametrize("missing", [False, True])
def test_raw_v3_active_required_statistics_cannot_be_guessed(field, missing):
    from bot.services.raw_boxscore import RawBoxScoreClient, BoxScoreResponseError

    stats = {"points": 2, "reboundsTotal": 1, "assists": 0, "minutes": "PT01M00S"}
    if missing:
        stats.pop(field)
    else:
        stats[field] = None
    game = {"gameId": "0012600001", "homeTeam": {"teamId": 1, "players": [{"statistics": stats}]},
            "awayTeam": {"teamId": 2, "players": [{"statistics": stats}]}}
    with pytest.raises(BoxScoreResponseError):
        RawBoxScoreClient.game({"boxScoreTraditional": game}, "0012600001")


@pytest.mark.asyncio
@pytest.mark.parametrize("wrong", ["identity", "duplicate", "division", "season"])
async def test_independent_team_metadata_rejects_unproven_classification(monkeypatch, wrong):
    from bot.services import team_metadata_source

    tid = 1610612744
    row = [tid, "West", "Pacific", "2026-27"]
    if wrong == "identity":
        row[0] = 1610612757
    if wrong == "division":
        row[2] = "Atlantic"
    if wrong == "season":
        row[3] = "2025-26"
    rows = [row, row] if wrong == "duplicate" else [row]
    raw = {"resultSets": [{"name": "TeamInfoCommon", "headers": ["TEAM_ID", "TEAM_CONFERENCE", "TEAM_DIVISION", "SEASON_YEAR"],
                            "rowSet": rows}]}
    monkeypatch.setattr(team_metadata_source, "TeamInfoCommon", lambda **kwargs: SimpleNamespace(get_dict=lambda: raw))

    async def execute(request):
        return request()

    transport = SimpleNamespace(_proxy=None, _execute_with_resilience=execute)
    with pytest.raises(ValueError):
        await team_metadata_source.TeamMetadataSource().fetch(transport, tid, "2026-27")


@pytest.mark.asyncio
async def test_team_metadata_publication_populates_card_without_standings(storage):
    from bot.schemas.team import TeamMetadataDTO
    from bot.services.local_stats_provider import current_season

    tid = 1610612744
    args = {"team_id": tid, "season": current_season()}
    async with storage() as session:
        session.add(Team(id=tid, full_name="Golden State Warriors", abbreviation="GSW", conference="", division=""))
        await session.commit()
        observation = SnapshotInput(data_key=request_key("get_team_metadata", args), kind="get_team_metadata",
            payload={"value": TeamMetadataDTO(team_id=tid, conference="West", division="Pacific").model_dump(mode="json")},
            source="nba_stats", source_family="nba", source_version="1", fetched_at=datetime.now(timezone.utc))
        _, accepted, _ = await SyncRepository(session).publish(observation)
        assert accepted
    async with storage() as session:
        team = await session.get(Team, tid)
        assert (team.conference, team.division) == ("West", "Pacific")
        assert await session.scalar(text("SELECT count(*) FROM current_team_metadata_evidence WHERE team_id=:id"), {"id": tid}) == 2
        assert await session.scalar(select(func.count()).select_from(DataSnapshot).where(DataSnapshot.kind == "get_standings")) == 0


@pytest.mark.asyncio
async def test_team_metadata_writer_failure_rolls_back_snapshot_and_team(storage, monkeypatch):
    from bot.database import team_metadata
    from bot.services.local_stats_provider import current_season

    tid = 1610612744
    args = {"team_id": tid, "season": current_season()}
    original = team_metadata.apply_team_metadata

    async def fail_after_metadata(write_session, observation):
        await original(write_session, observation)
        raise RuntimeError("injected transaction failure")

    monkeypatch.setattr(team_metadata, "apply_team_metadata", fail_after_metadata)
    async with storage() as session:
        session.add(Team(id=tid, full_name="Golden State Warriors", abbreviation="GSW", conference="", division=""))
        await session.commit()
        observation = SnapshotInput(data_key=request_key("get_team_metadata", args), kind="get_team_metadata",
            payload={"value": {"team_id": tid, "conference": "West", "division": "Pacific"}},
            source="nba_stats", source_family="nba", source_version="1", fetched_at=datetime.now(timezone.utc))
        with pytest.raises(RuntimeError, match="transaction failure"):
            await SyncRepository(session).publish(observation)
    async with storage() as session:
        assert (await session.get(Team, tid)).conference == ""
        assert await session.scalar(select(func.count()).select_from(DataSnapshot)) == 0


@pytest.mark.asyncio
async def test_existing_static_team_metadata_does_not_queue_network_work(storage):
    tid = 1610612744
    async with storage() as session:
        session.add(Team(id=tid, full_name="Golden State Warriors", abbreviation="GSW", conference="West", division="Pacific"))
        await session.commit()
    metadata = await LocalStatsProvider(session_factory=storage).get_team_metadata(tid)
    assert metadata.conference == "West" and metadata.division == "Pacific"
    async with storage() as session:
        assert await session.scalar(select(func.count()).select_from(SyncJob)) == 0


@pytest.mark.asyncio
async def test_live_screen_updates_share_render_and_skip_unchanged_messages():
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    service = LiveScreenUpdates()
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())
    render = AsyncMock(return_value=RenderedLiveView("score 50-57", None, True))
    service.configure(bot, render)
    view = LiveView("scoreboard", "2026-10-07")
    service.register(1, 101, view)
    service.register(2, 202, view)
    try:
        await service.tick()
        assert render.await_count == 1
        assert bot.edit_message_text.await_count == 2
        await service.tick()
        assert render.await_count == 2
        assert bot.edit_message_text.await_count == 2
        render.return_value = RenderedLiveView("score 52-57", None, True)
        await service.tick()
        assert bot.edit_message_text.await_count == 4
    finally:
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_screen_subscription_is_bounded_expires_and_stops_after_final():
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    clock = [0.0]
    service = LiveScreenUpdates(capacity=2, ttl_seconds=180, clock=lambda: clock[0])
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())
    render = AsyncMock(return_value=RenderedLiveView("FINAL", None, False))
    view = LiveView("scoreboard", "2026-10-07")
    service.register(1, 101, view)
    clock[0] = 1
    service.register(2, 202, view)
    service.register(3, 303, view)
    assert (1, 101) not in service.subscriptions
    service.configure(bot, render)
    try:
        clock[0] = 181
        await service.tick()
        assert not service.subscriptions
        render.assert_not_awaited()
        clock[0] = 182
        service.register(1, 101, view)
        await service.tick()
        assert bot.edit_message_text.await_count == 1
        assert not service.subscriptions
    finally:
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_screen_flood_control_pauses_edits_until_retry_deadline():
    from aiogram.exceptions import TelegramRetryAfter
    from aiogram.methods import EditMessageText
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    clock = [0.0]
    service = LiveScreenUpdates(clock=lambda: clock[0])
    error = TelegramRetryAfter(EditMessageText(chat_id=1, message_id=1, text="score"), "flood", retry_after=30)
    bot = SimpleNamespace(edit_message_text=AsyncMock(side_effect=error), edit_message_caption=AsyncMock())
    render = AsyncMock(return_value=RenderedLiveView("score", None, True))
    service.register(1, 1, LiveView("scoreboard", "2026-10-07"))
    service.configure(bot, render)
    try:
        await service.tick()
        clock[0] = 29
        await service.tick()
        assert bot.edit_message_text.await_count == 1
        bot.edit_message_text.side_effect = None
        clock[0] = 30
        await service.tick()
        assert bot.edit_message_text.await_count == 2
    finally:
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_screen_navigation_cancels_pending_old_edit():
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    service = LiveScreenUpdates()
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())
    view = LiveView("scoreboard", "2026-10-07")

    async def render(requested_view):
        service.cancel(1, 101)
        return RenderedLiveView("old score", None, True)

    service.configure(bot, render)
    service.register(1, 101, view)
    try:
        await service.tick()
        bot.edit_message_text.assert_not_awaited()
        assert not service.subscriptions
    finally:
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_screen_caption_edit_and_status_footer_are_applied_once():
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    service = LiveScreenUpdates()
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())

    async def render(view):
        note_read(stale=True, queued=True)
        return RenderedLiveView("score", None, True)

    service.configure(bot, render)
    service.register(1, 101, LiveView("scoreboard", "2026-10-07"), caption=True)
    token = screen_reads.set(())
    try:
        await service.tick()
        content = bot.edit_message_caption.await_args.kwargs["caption"]
        assert "Данные устарели" not in content
        assert content.count("в очереди") == 1
        bot.edit_message_text.assert_not_awaited()
        assert screen_reads.get() == ()
    finally:
        screen_reads.reset(token)
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_auto_edit_and_manual_navigation_share_message_lock():
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView, RenderedLiveView

    service = LiveScreenUpdates()
    entered = asyncio.Event()
    release = asyncio.Event()
    navigation_started = asyncio.Event()
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())

    async def render(view):
        entered.set()
        await release.wait()
        return RenderedLiveView("old score", None, True)

    async def navigate():
        navigation_started.set()
        async with service.message_lock(1, 101):
            service.cancel(1, 101)
            await bot.edit_message_text(chat_id=1, message_id=101, text="team card")

    service.configure(bot, render)
    service.register(1, 101, LiveView("scoreboard", "2026-10-07"))
    auto = asyncio.create_task(service.tick())
    nav = None
    try:
        await asyncio.wait_for(entered.wait(), 2)
        nav = asyncio.create_task(navigate())
        await asyncio.wait_for(navigation_started.wait(), 2)
        assert not nav.done()
        release.set()
        await asyncio.wait_for(asyncio.gather(auto, nav), 2)
        assert [call.kwargs["text"] for call in bot.edit_message_text.await_args_list] == ["old score", "team card"]
        assert not service.subscriptions
    finally:
        release.set()
        await asyncio.gather(auto, *([nav] if nav else []), return_exceptions=True)
        await service.shutdown()


@pytest.mark.asyncio
async def test_live_auto_box_tracks_latest_worker_snapshot_and_finishes_subscription(storage, monkeypatch):
    """Closed E2E: source worker publication updates an already opened live message."""
    from bot.handlers import scoreboard as handlers
    from bot.services.live_screen_updates import LiveScreenUpdates, LiveView

    class UpdatingProtocolTransport:
        cache = CacheService()
        points = 10
        phase = "live"

        async def get_game_box_score(self, game_id):
            value = box(status=self.phase, points=self.points)
            observe_response("nba_stats", value.model_dump(mode="json"))
            return value

    transport = UpdatingProtocolTransport()
    local = LocalStatsProvider(session_factory=storage)
    monkeypatch.setattr(handlers, "stats_provider", local)
    args = {"game_id": "0012600001"}
    worker = BackgroundSyncWorker(source_handlers(transport, session_factory=storage), session_factory=storage)
    async def elapse_refresh_interval():
        async with storage() as session:
            job = await session.scalar(select(SyncJob).where(SyncJob.operation == "get_game_box_score"))
            job.next_attempt_at = datetime.now(timezone.utc).replace(tzinfo=None)
            await session.commit()
    await local.refresh("get_game_box_score", args, priority=100)
    assert await worker.run_once()
    initial = await local.get_game_box_score(args["game_id"])
    service = LiveScreenUpdates()
    bot = SimpleNamespace(edit_message_text=AsyncMock(), edit_message_caption=AsyncMock())
    service.configure(bot, handlers.render_live_view)
    service.register(1, 101, LiveView("box", "2026-10-06", args["game_id"]))
    token = screen_reads.set(())
    try:
        await service.tick()
        assert "— 10" in bot.edit_message_text.await_args.kwargs["text"]
        transport.points = 13
        await local.refresh("get_game_box_score", args, priority=100, retry_failed=True)
        assert not await worker.run_once()
        await elapse_refresh_interval()
        assert await worker.run_once()
        latest = await local.get_game_box_score(args["game_id"])
        assert latest.snapshot_id != initial.snapshot_id
        await service.tick()
        content = bot.edit_message_text.await_args.kwargs["text"]
        assert "— 13" in content
        assert content.count("Получено от источника: ") == 1
        assert latest.fetched_at.astimezone(timezone(timedelta(hours=3))).strftime("%d.%m.%Y %H:%M:%S МСК") in content
        transport.phase = "final"
        await local.refresh("get_game_box_score", args, priority=100, retry_failed=True)
        assert not await worker.run_once()
        await elapse_refresh_interval()
        assert await worker.run_once()
        await service.tick()
        assert not service.subscriptions
    finally:
        screen_reads.reset(token)
        await service.shutdown()


@pytest.mark.parametrize("side", ["home", "away"])
def test_selected_empty_team_is_explained_while_other_team_remains_visible(side):
    from bot.handlers.scoreboard import render_box_view

    protocol = box()
    selected = protocol.home_team if side == "home" else protocol.away_team
    selected.starters.clear()
    selected.bench.clear()
    selected.all_players.clear()
    missing = render_box_view(protocol, side, 1)
    assert "статистика игроков выбранной команды пока не получена" in missing.text
    assert "<pre>" not in missing.text
    assert missing.live
    available = render_box_view(protocol, "away" if side == "home" else "home", 1)
    assert "<pre>" in available.text
    assert "Состав: 1" in available.text
    assert "пока не получена" not in available.text
