"""Regression coverage for persisted projections, retired jobs and navigation."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.background_sync import BackgroundSyncWorker
from bot.services.local_stats_provider import current_season, request_key
from bot.services.sync_sources import source_handlers
from sqlalchemy import select
from test_local_stats_provider import maker as maker


@pytest.mark.asyncio
async def test_team_projection_keeps_original_observation_and_never_fetches(maker):
    season = current_season()
    now = datetime.now(timezone.utc) - timedelta(minutes=2)
    rows = [TeamAdvancedStatsDTO(team_id=tid, team_name="NBA", season=season,
            is_preseason_empty=True) for tid in range(1610612737, 1610612767)]
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_league_team_ratings", {"season":season,"force_refresh":False}),
            kind="get_league_team_ratings", payload={"value":[r.model_dump(mode="json") for r in rows],
                "responses":[{"fetched_at":now.isoformat()}]}, source="fixture", source_family="nba",
            source_version="test", fetched_at=now, fresh_until=now+timedelta(hours=18), coverage_status="complete"))
    transport=SimpleNamespace(live_source_mode="stats_only",get_team_stats=AsyncMock(side_effect=AssertionError("network")))
    fetch=source_handlers(transport,session_factory=maker)["get_team_stats"]
    for row in rows:
        result=await fetch({"team_id":row.team_id,"season":season})
        assert result.fetched_at==now and result.payload["value"]["team_id"]==row.team_id
        assert result.payload["value"]["ortg"] is None
        assert result.payload["derived_from"]["fetched_at"]==now.isoformat()
    transport.get_team_stats.assert_not_awaited()




def test_team_back_links_to_all_and_original_payroll_page():
    from bot.teams.keyboards import TeamNavCallback, get_team_card_kb
    kb=get_team_card_kb(1610612738,conference="East",origin_page=3)
    callbacks=[TeamNavCallback.unpack(b.callback_data) for row in kb.inline_keyboard for b in row]
    assert next(c for c in callbacks if c.action=="conf").conference=="All"
    assert next(c for c in callbacks if c.action=="payroll_rank").page==3


def test_box_origin_date_survives_pages_refresh_and_legacy_buttons():
    from bot.live.keyboards import (
        BoxScoreNavCallback,
        ScoreboardNavCallback,
        get_box_score_kb,
    )
    box=SimpleNamespace(game_id="0012600036",game_date="2026-10-09",snapshot_id=123)
    kb=get_box_score_kb(box,"home",1,2,date_str="2026-10-08")
    for row in kb.inline_keyboard:
        for button in row:
            assert len(button.callback_data.encode()) <= 64
            if button.callback_data.startswith("boxscore:"):
                assert BoxScoreNavCallback.unpack(button.callback_data).date_str=="2026-10-08"
            elif button.callback_data.startswith("sb_nav:"):
                assert ScoreboardNavCallback.unpack(button.callback_data).date_str=="2026-10-08"
    assert BoxScoreNavCallback.unpack("boxscore:0012600036:home:1").date_str==""
    assert BoxScoreNavCallback.unpack("boxscore:0012600036:home:1:123:page").date_str==""


@pytest.mark.asyncio
async def test_stale_box_reference_enqueues_its_own_nba_date(maker):
    from bot.services.sync_sources import align_box_with_scoreboard
    from test_stats_only_publication import box, save_board
    await save_board(maker, age=181)
    with pytest.raises(ValueError, match="phase reference is stale"):
        await align_box_with_scoreboard(box(), maker)
    async with maker() as session:
        job = await session.scalar(select(SyncJob))
        assert job.operation == "get_scoreboard"
        assert job.arguments == {"game_date": "2026-10-06"}
        assert job.priority == 100




@pytest.mark.asyncio
@pytest.mark.parametrize("old_rating,accepted", [(0, True), (110, False)])
async def test_empty_projection_replaces_placeholders_but_preserves_observations(maker, old_rating, accepted):
    from bot.services.sync_sources import observed_fields
    season = current_season()
    arguments = {"team_id":1610612737, "season":season}
    key = request_key("get_team_stats", arguments)
    old = TeamAdvancedStatsDTO(team_id=arguments["team_id"], team_name="Atlanta Hawks",
                              season=season, ortg=old_rating, is_preseason_empty=True)
    now = datetime.now(timezone.utc)
    async with maker() as session:
        base = SnapshotInput(data_key=key, kind="get_team_stats", source="fixture", source_family="nba",
            source_version="test", fetched_at=now-timedelta(minutes=1), payload={"value":old.model_dump(mode="json")},
            known_fields=observed_fields(old.model_dump(mode="json")))
        await SyncRepository(session).publish(base)
        new = old.model_copy(update={"ortg":None}).model_dump(mode="json")
        result = await SyncRepository(session).publish(base.model_copy(update={
            "payload":{"value":new}, "fetched_at":now, "known_fields":observed_fields(new)}))
        assert result[1] is accepted


@pytest.mark.asyncio
async def test_retired_leaders_job_is_retained_without_contacting_source(maker):
    from bot.database.write_operations import write_transaction

    key = 'retired-leaders-job'

    async def seed(session):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(SyncJob(data_key=key, operation='get_league_leaders',
                            arguments={'season': current_season()}, priority=20,
                            created_at=now, updated_at=now, next_attempt_at=now))

    async with maker() as session:
        await write_transaction(session, seed)
    transport = SimpleNamespace(live_source_mode='stats_only',
                                _execute_with_resilience=AsyncMock(side_effect=AssertionError('unexpected source request')))
    handlers = source_handlers(transport, session_factory=maker)
    assert 'get_league_leaders' not in handlers
    assert await BackgroundSyncWorker(handlers, session_factory=maker).run_once()
    async with maker() as session:
        saved = await session.scalar(select(SyncJob).where(SyncJob.data_key == key))
        assert saved is not None
        assert saved.state == 'failed'
        assert saved.last_error == 'unsupported_operation'
        assert saved.network_attempts == 0
    transport._execute_with_resilience.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize('text', ['/leaders', '/help', '/leaders@fixture_bot', '/help@fixture_bot'])
async def test_removed_commands_do_not_reach_handlers_search_or_network(text):
    from unittest.mock import Mock

    from aiogram import Bot
    from aiogram.dispatcher.event.bases import UNHANDLED
    from aiogram.types import Chat, Message, User
    import bot.teams.handlers as team
    from bot.handlers import common

    bot = Bot(token='123456789:AA_PLACEHOLDER_NO_POLL')
    bot.me = AsyncMock(return_value=SimpleNamespace(username='fixture_bot'))
    bot.session.make_request = AsyncMock(side_effect=AssertionError('unexpected Telegram request'))
    search = SimpleNamespace(players=[], search=Mock(side_effect=AssertionError('unexpected player search')),
                             load_from_repository=AsyncMock(side_effect=AssertionError('unexpected catalogue read')))
    services = SimpleNamespace(search=search, teams=SimpleNamespace())
    message = Message(message_id=1, date=datetime.now(timezone.utc),
                      chat=Chat(id=1, type='private'), from_user=User(id=1, is_bot=False, first_name='Fixture'),
                      text=text).as_(bot)
    try:
        result = await team.router.propagate_event(update_type='message', event=message, services=services, bot=bot)
        assert result is UNHANDLED
        await common.router.propagate_event(update_type='message', event=message, services=services, bot=bot,
                                            player_repo=SimpleNamespace())
        search.search.assert_not_called()
        search.load_from_repository.assert_not_awaited()
        bot.session.make_request.assert_not_awaited()
    finally:
        await bot.session.close()
