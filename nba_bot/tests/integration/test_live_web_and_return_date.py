"""Live recovery and the unavailable-box retry must preserve the NBA date."""
from datetime import datetime, timezone
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from test_local_stats_provider import maker
from test_stats_only_publication import box, save_board
from bot.database.repositories.sync import SyncRepository
from bot.handlers import scoreboard
from bot.keyboards.scoreboard import BoxScoreNavCallback, ScoreboardNavCallback
from bot.schemas.sync import SnapshotInput
from bot.services.cache_service import CacheService
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.nba_web_boxscore import parse_game_page
from bot.services.raw_boxscore import BoxScoreResponseError
from bot.services.request_budget import RefreshBudget, refresh_budget
from bot.services.source_observation import observe_response
from bot.services.sync_sources import source_handlers


def web_game():
    def team(team_id):
        return {"teamId": team_id, "players": [{"personId": team_id,
            "played": "1", "statistics": {"minutes": "PT01M00S", "points": 2,
                "reboundsTotal": 1, "assists": 0}}]}
    return {"gameId": "0012600033", "gameStatus": 2, "gameEt": "2026-10-06T19:00:00-04:00",
            "homeTeam": team(1), "awayTeam": team(2)}


@pytest.mark.parametrize("corruption", [None, "identity", "players", "statistics", "date", "phase"])
def test_official_page_requires_matching_complete_game(corruption):
    game = web_game()
    if corruption == "identity":
        game["gameId"] = "0012600000"
    elif corruption == "players":
        game["homeTeam"]["players"] = []
    elif corruption == "statistics":
        del game["homeTeam"]["players"][0]["statistics"]["points"]
    elif corruption == "date":
        game["gameEt"] = "2026-10-06"
    elif corruption == "phase":
        game["gameStatus"] = 0
    html = '<script type="application/json" id="__NEXT_DATA__">' + json.dumps(
        {"props": {"pageProps": {"game": game}}}) + '</script>'
    if corruption:
        with pytest.raises(BoxScoreResponseError):
            parse_game_page(html, "0012600033")
    else:
        assert parse_game_page(html, "0012600033") == game


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["scheduled", "live", "final"])
async def test_live_page_uses_one_request_and_independent_origin(maker, phase):
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    await save_board(maker, phase=phase)
    now = datetime.now(timezone.utc)
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(data_key="source-pause:nba_stats",
            kind="source_pause", payload={"status":403,"until":now.replace(year=now.year+1).isoformat()},
            source="fixture", source_family="internal", source_version="test", fetched_at=now))

    async def fetch_web(game_id):
        refresh_budget.get().consume()
        observe_response("nba_web_boxscore", web_game())
        value = box()
        home = value.home_team.model_copy(update={"all_players":[
            BoxScorePlayerItemDTO(player_id=1, player_name="Home", minutes="1:00", pts=0)]})
        away = value.away_team.model_copy(update={"all_players":[
            BoxScorePlayerItemDTO(player_id=2, player_name="Away", minutes="1:00", pts=0)]})
        return value.model_copy(update={"home_team":home,"away_team":away,
                                       "game_date":"2026-10-06", "status":phase})
    transport = SimpleNamespace(live_source_mode="stats_only", cache=CacheService(),
        get_game_box_score=AsyncMock(side_effect=AssertionError("empty Stats route must not run")),
        _fetch_nba_web_box_score=AsyncMock(side_effect=fetch_web))
    budget = RefreshBudget(remaining=1)
    token = refresh_budget.set(budget)
    try:
        result = await source_handlers(transport, session_factory=maker)["get_game_box_score"](
            {"game_id":"0012600033"})
    finally:
        refresh_budget.reset(token)
    assert budget.remaining == 0
    assert result.game_status == phase
    assert result.payload["phase_reference"]["game_date"] == "2026-10-06"
    transport.get_game_box_score.assert_not_awaited()
    transport._fetch_nba_web_box_score.assert_awaited_once()


@pytest.mark.asyncio
async def test_old_next_day_button_and_retry_return_to_match_date(maker, monkeypatch):
    await save_board(maker)
    local = LocalStatsProvider(session_factory=maker)
    monkeypatch.setattr(scoreboard, "stats_provider", local)
    edit = AsyncMock()
    monkeypatch.setattr(scoreboard, "safe_edit_content", edit)
    monkeypatch.setattr(scoreboard.live_screen_updates, "register", lambda *args, **kwargs: None)
    callback = AsyncMock()
    await scoreboard.callback_scoreboard_game_detail(callback, ScoreboardNavCallback(
        action="game", date_str="2026-10-07", game_id="0012600033"))
    kb = edit.call_args.kwargs["reply_markup"]
    back = ScoreboardNavCallback.unpack(kb.inline_keyboard[-1][0].callback_data)
    assert back.date_str == "2026-10-06" and back.action == "date"
    # No Box Score exists: the actual unavailable-screen path must preserve the date.
    await scoreboard.callback_scoreboard_box_score(callback, BoxScoreNavCallback(
        game_id="0012600033", team_side="home", date_str=""))
    kb = edit.call_args.kwargs["reply_markup"]
    retry = BoxScoreNavCallback.unpack(kb.inline_keyboard[0][0].callback_data)
    back = ScoreboardNavCallback.unpack(kb.inline_keyboard[1][0].callback_data)
    assert retry.date_str == back.date_str == "2026-10-06"


@pytest.mark.asyncio
async def test_refresh_shows_pending_then_new_publication_and_live_pagination(maker):
    from datetime import timedelta
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    from bot.services.local_stats_provider import request_key
    from bot.services.screen_data_status import append_data_status, screen_reads
    from bot.services.live_screen_updates import LiveView
    await save_board(maker)
    now = datetime.now(timezone.utc)
    gid = "0012600033"
    key = request_key("get_game_box_score", {"game_id": gid})
    def observation(points, stamp):
        value = box().model_copy(update={"status":"live", "game_date":"2026-10-06"})
        home = value.home_team.model_copy(update={"total_score":points, "all_players":[
            BoxScorePlayerItemDTO(player_id=1, player_name="Home", minutes="2:00", pts=points)]})
        away = value.away_team.model_copy(update={"all_players":[
            BoxScorePlayerItemDTO(player_id=2, player_name="Away", minutes="2:00", pts=0)]})
        value = value.model_copy(update={"home_team":home, "away_team":away})
        return SnapshotInput(data_key=key, kind="get_game_box_score",
            payload={"value":value.model_dump(mode="json")}, source="nba:upstream",
            source_family="nba", source_version="stats-web-v3", fetched_at=stamp,
            fresh_until=stamp+timedelta(minutes=1), game_status="live")
    async with maker() as session:
        old = await SyncRepository(session).publish(observation(2,now))
    local = LocalStatsProvider(session_factory=maker)
    token = screen_reads.set(())
    try:
        await local.refresh("get_game_box_score", {"game_id":gid}, priority=100)
        value = await local.get_game_box_score(gid)
        assert value.home_team.total_score == 2
        text = append_data_status("Protocol")
        assert "Данные на" in text and "в очереди" not in text
        assert screen_reads.get()[-1][3] is True
        async with maker() as session:
            await SyncRepository(session).publish(observation(5,now+timedelta(seconds=1)))
        # Even a button packed from the old screen must use new LIVE statistics.
        value = await local.get_game_box_score(gid, snapshot_id=old[0])
        assert value.home_team.total_score == 5
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
async def test_identical_page_does_not_claim_statistics_changed(maker):
    from datetime import timedelta
    from bot.services.local_stats_provider import request_key
    from bot.services.screen_data_status import append_data_status, note_read, screen_reads
    await save_board(maker,phase="scheduled")
    from bot.services.source_observation import transport_evidence
    now = datetime.now(timezone.utc)
    stamps = iter((now-timedelta(seconds=2), now-timedelta(seconds=1)))
    async def fetch_web(game_id):
        observe_response("nba_web_boxscore", web_game())
        transport_evidence.get().responses[-1]["fetched_at"] = next(stamps).isoformat()
        return box().model_copy(update={"game_date":"2026-10-06"})
    transport = SimpleNamespace(live_source_mode="stats_only", cache=CacheService(),
        _fetch_nba_web_box_score=fetch_web)
    fetch = source_handlers(transport,session_factory=maker)["get_game_box_score"]
    first = await fetch({"game_id":"0012600033"})
    async with maker() as session:
        await SyncRepository(session).publish(first)
    second = await fetch({"game_id":"0012600033"})
    assert second.payload["statistics_unchanged"] is True
    assert second.payload["statistics_observed_at"] == first.payload["statistics_observed_at"]
    async with maker() as session:
        assert (await SyncRepository(session).publish(second))[1]
        saved = await SyncRepository(session).latest(request_key("get_game_box_score", {"game_id":"0012600033"}))
    token = screen_reads.set(())
    try:
        note_read(saved)
        text = append_data_status("Protocol")
        assert "Источник вернул прежнюю статистику." not in text
        assert "Данные на" in text and "Получено от источника:" not in text
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
@pytest.mark.parametrize("reference_pending", [False, True])
async def test_unsynchronized_page_keeps_previous_and_schedules_short_retry(maker, reference_pending):
    from datetime import timedelta
    from sqlalchemy import select
    from bot.database.models import SyncJob
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    from bot.services.background_sync import BackgroundSyncWorker
    from bot.services.local_stats_provider import request_key
    await save_board(maker, age=181 if reference_pending else 0)
    gid = "0012600033"
    key = request_key("get_game_box_score", {"game_id":gid})
    async def fetch_web(game_id):
        observe_response("nba_web_boxscore", web_game())
        value = box().model_copy(update={"status":"live", "game_date":"2026-10-06"})
        home = value.home_team.model_copy(update={"total_score":3, "all_players":[
            BoxScorePlayerItemDTO(player_id=1,player_name="Home",minutes="1:00",pts=2)]})
        away = value.away_team.model_copy(update={"all_players":[
            BoxScorePlayerItemDTO(player_id=2,player_name="Away",minutes="1:00",pts=0)]})
        return value.model_copy(update={"home_team":home,"away_team":away})
    transport = SimpleNamespace(live_source_mode="stats_only",cache=CacheService(),
                                _fetch_nba_web_box_score=fetch_web)
    async with maker() as session:
        await SyncRepository(session).enqueue(key,"get_game_box_score",{"game_id":gid},priority=100)
    worker = BackgroundSyncWorker(source_handlers(transport,session_factory=maker),session_factory=maker)
    assert await worker.run_once()
    async with maker() as session:
        job = await session.scalar(select(SyncJob).where(SyncJob.data_key==key))
        assert job.state == "pending" and job.last_error == "UnsynchronizedBoxScoreError"
        delay = (job.next_attempt_at.replace(tzinfo=timezone.utc)-datetime.now(timezone.utc)).total_seconds()
        assert 25 < delay <= 30
        assert await SyncRepository(session).latest(key) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("played", [False, True])
async def test_page_can_drop_nonparticipant_but_not_playing_stats(maker, played):
    from datetime import timedelta
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    from bot.services.local_stats_provider import request_key
    from bot.services.sync_sources import observed_fields
    now=datetime.now(timezone.utc)
    value=box().model_copy(update={"status":"live", "game_date":"2026-10-06"})
    removed=BoxScorePlayerItemDTO(player_id=99,player_name="Removed",
        minutes="1:00" if played else "DNP",is_dnp=not played)
    stable=BoxScorePlayerItemDTO(player_id=1,player_name="Stable",minutes="2:00")
    home=value.home_team.model_copy(update={"all_players":[stable,removed]})
    value=value.model_copy(update={"home_team":home})
    async with maker() as session:
        def observation(raw, stamp):
            body=raw.model_dump(mode="json")
            return SnapshotInput(data_key=request_key("get_game_box_score",{"game_id":raw.game_id}),
                kind="get_game_box_score",payload={"value":body},source="nba:upstream",
                source_family="nba",source_version="stats-web-v3",fetched_at=stamp,
                game_status="live",coverage_status="complete",known_fields=observed_fields(body))
        assert (await SyncRepository(session).publish(observation(value,now)))[1]
        newer=value.model_copy(update={"home_team":home.model_copy(update={"all_players":[stable]})})
        result=await SyncRepository(session).publish(observation(newer,now+timedelta(seconds=1)))
        assert result[1] == (not played)
        assert result[2] == ("lost_known_fields" if played else None)


@pytest.mark.asyncio
@pytest.mark.parametrize("board_newer", [False, True])
async def test_game_card_and_day_share_web_score_even_when_board_lags(maker, monkeypatch, board_newer):
    from datetime import timedelta
    from bot.services.local_stats_provider import request_key
    from bot.services.live_screen_updates import LiveView
    from bot.services.screen_data_status import screen_reads
    await save_board(maker, phase="scheduled")
    now = datetime.now(timezone.utc)
    value = box().model_copy(update={"status":"live", "game_date":"2026-10-06",
        "game_clock":"Q2 04:32", "home_team":box().home_team.model_copy(update={
            "total_score":57,"periods":[30,27]}),
        "away_team":box().away_team.model_copy(update={"total_score":45,"periods":[20,25]})})
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_game_box_score", {"game_id":value.game_id}),
            kind="get_game_box_score", payload={"value":value.model_dump(mode="json")},
            source="nba:upstream",source_family="nba",source_version="stats-web-v3",
            fetched_at=now,fresh_until=now+timedelta(seconds=60),game_status="live"))
        if board_newer:
            saved = await SyncRepository(session).latest(request_key("get_scoreboard", {"game_date":value.game_date}))
            await SyncRepository(session).publish(SnapshotInput(data_key=saved.data_key,
                kind="get_scoreboard",payload=saved.payload,source=saved.source,
                source_family=saved.source_family,source_version=saved.source_version,
                fetched_at=now+timedelta(seconds=1),fresh_until=now+timedelta(seconds=60)))
    local=LocalStatsProvider(session_factory=maker)
    monkeypatch.setattr(scoreboard,"stats_provider",local)
    token=screen_reads.set(())
    try:
        board=await local.get_scoreboard(value.game_date)
        game=board.games[0]
        assert game.home_score == 57 and game.away_score == 45
        assert game.game_clock == "Q2 04:32" and game.home_periods == [30,27]
        assert game.score_fetched_at == now
        assert scoreboard.score_time(board) == now
        rendered=await scoreboard.render_live_view(LiveView("game", "2026-10-07",value.game_id))
        assert "BBB 45 — 57 AAA" in rendered.text and "Q2 04:32" in rendered.text
        back=ScoreboardNavCallback.unpack(rendered.reply_markup.inline_keyboard[-1][0].callback_data)
        assert back.date_str == value.game_date
        await local.invalidate_scoreboard_cache(value.game_date)
        from sqlalchemy import select
        from bot.database.models import SyncJob
        async with maker() as session:
            jobs=list(await session.scalars(select(SyncJob)))
        assert {job.operation for job in jobs} == {"get_scoreboard","get_game_box_score"}
    finally:
        screen_reads.reset(token)


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ["date", "team", "game_id", "rejected", "regression"])
async def test_web_score_projection_preserves_identity_and_accepted_phase(maker, corruption):
    from datetime import timedelta
    from bot.services.local_stats_provider import request_key
    await save_board(maker,phase="final" if corruption=="regression" else "live")
    now=datetime.now(timezone.utc)
    value=box().model_copy(update={"status":"live", "game_date":"2026-10-06",
        "home_team":box().home_team.model_copy(update={"total_score":57})})
    key_game_id = value.game_id
    if corruption=="date":
        value=value.model_copy(update={"game_date":"2026-10-07"})
    elif corruption=="team":
        value=value.model_copy(update={"home_team":value.home_team.model_copy(update={"team_id":9})})
    elif corruption=="game_id":
        value=value.model_copy(update={"game_id":"0012600099"})
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_game_box_score", {"game_id":key_game_id}),
            kind="get_game_box_score",payload={"value":value.model_dump(mode="json")},
            source="nba:upstream",source_family="nba",source_version="stats-web-v3",
            fetched_at=now,game_status="live",
            verification_status="disputed" if corruption=="rejected" else "source_matched"))
    board=await LocalStatsProvider(session_factory=maker).get_scoreboard("2026-10-06")
    assert board.games[0].home_score is None


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["live","final"])
async def test_web_phase_does_not_wait_for_old_daily_board(maker, phase):
    from bot.schemas.scoreboard import BoxScorePlayerItemDTO
    await save_board(maker,phase="scheduled",age=600)
    async def fetch_web(game_id):
        observe_response("nba_web_boxscore",web_game())
        value=box().model_copy(update={"game_date":"2026-10-06","status":phase})
        home=value.home_team.model_copy(update={"all_players":[BoxScorePlayerItemDTO(
            player_id=1,player_name="Home",minutes="1:00")]})
        away=value.away_team.model_copy(update={"all_players":[BoxScorePlayerItemDTO(
            player_id=2,player_name="Away",minutes="1:00")]})
        return value.model_copy(update={"home_team":home,"away_team":away})
    transport=SimpleNamespace(live_source_mode="stats_only",cache=CacheService(),
                             _fetch_nba_web_box_score=fetch_web)
    result=await source_handlers(transport,session_factory=maker)["get_game_box_score"](
        {"game_id":"0012600033"})
    assert result.game_status == phase
    async with maker() as session:
        assert (await SyncRepository(session).publish(result))[1]
    board=await LocalStatsProvider(session_factory=maker).get_scoreboard("2026-10-06")
    assert board.games[0].status.value == phase


@pytest.mark.asyncio
async def test_game_refresh_enqueues_web_job_and_preserves_return_date(maker, monkeypatch):
    from sqlalchemy import select
    from bot.database.models import SyncJob
    await save_board(maker)
    local=LocalStatsProvider(session_factory=maker)
    monkeypatch.setattr(scoreboard,"stats_provider",local)
    monkeypatch.setattr(scoreboard.refresh_cooldown,"allow",lambda *args:True)
    edit=AsyncMock()
    monkeypatch.setattr(scoreboard,"safe_edit_content",edit)
    monkeypatch.setattr(scoreboard.live_screen_updates,"register",lambda *args,**kwargs:None)
    await scoreboard.callback_scoreboard_game_detail(AsyncMock(),ScoreboardNavCallback(
        action="game_refresh",date_str="2026-10-07",game_id="0012600033"))
    kb=edit.call_args.kwargs["reply_markup"]
    refresh=ScoreboardNavCallback.unpack(kb.inline_keyboard[0][0].callback_data)
    back=ScoreboardNavCallback.unpack(kb.inline_keyboard[-1][0].callback_data)
    assert refresh.action == "game_refresh" and refresh.game_id == "0012600033"
    assert len(refresh.pack().encode()) <= 64
    assert refresh.date_str == back.date_str == "2026-10-06"
    async with maker() as session:
        jobs=list(await session.scalars(select(SyncJob)))
    assert len(jobs) == 1
    assert jobs[0].operation == "get_game_box_score" and jobs[0].priority == 100


@pytest.mark.asyncio
@pytest.mark.parametrize("until_start", [None, -60, 179, 181, 600, 7200])
async def test_tipoff_checks_web_even_if_schedule_stays_scheduled(maker, until_start):
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from sqlalchemy import select
    from bot.database.models import SyncJob
    from bot.schemas.scoreboard import GameScoreEntryDTO, ScoreboardDTO
    from bot.services.local_stats_provider import request_key
    from bot.services.durable_live_scheduler import DurableLiveScheduler
    from bot.services.live_daemon import LiveDaemon
    now=datetime.now(timezone.utc)
    day=now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    start=None if until_start is None else now+timedelta(seconds=until_start)
    game=GameScoreEntryDTO(game_id="0012600033",home_team_id=1,home_team_name="Home",
        home_team_tri="AAA",away_team_id=2,away_team_name="Away",away_team_tri="BBB",
        status="scheduled",start_time_utc=start)
    board=ScoreboardDTO(date_str=day,games=[game])
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_scoreboard",{"game_date":day}),kind="get_scoreboard",
            payload={"value":board.model_dump(mode="json")},source="fixture",
            source_family="test",source_version="1",fetched_at=now,fresh_until=now+timedelta(hours=1)))
    local=LocalStatsProvider(session_factory=maker)
    scheduler=DurableLiveScheduler(local,LiveDaemon(local))
    scheduler.coverage.tick=AsyncMock()
    scheduler.postgame.catch_up=AsyncMock()
    await scheduler.tick()
    await scheduler.tick()
    async with maker() as session:
        jobs=list(await session.scalars(select(SyncJob).where(SyncJob.operation=="get_game_box_score")))
    expected = until_start is not None and until_start <= 180
    assert len(jobs) == int(expected)
    if expected:
        assert scheduler.next_delay <= 60
