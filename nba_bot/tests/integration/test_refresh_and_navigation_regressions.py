"""Regression coverage for persisted projections, bounded leaders and navigation."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select

from test_local_stats_provider import maker
from bot.database.models import SyncJob
from bot.database.repositories.sync import SyncRepository
from bot.schemas.sync import SnapshotInput
from bot.schemas.team import TeamAdvancedStatsDTO
from bot.services.local_stats_provider import request_key, current_season
from bot.services.sync_sources import source_handlers
from bot.services.background_sync import BackgroundSyncWorker


@pytest.mark.asyncio
async def test_team_projection_keeps_original_observation_and_never_fetches(maker):
    season = current_season(); now = datetime.now(timezone.utc) - timedelta(minutes=2)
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


@pytest.mark.asyncio
async def test_leaders_worker_has_budget_for_five_categories(maker):
    key=request_key("get_league_leaders",{"season":current_season()})
    async with maker() as session:
        await SyncRepository(session).enqueue(key,"get_league_leaders",{"season":current_season()})
    async def fetch(arguments):
        from bot.services.request_budget import refresh_budget
        for _ in range(5):refresh_budget.get().consume()
        return SnapshotInput(data_key=key,kind="get_league_leaders",payload={"value":{}},
            source="fixture",source_family="nba",source_version="test",fetched_at=datetime.now(timezone.utc))
    assert await BackgroundSyncWorker({"get_league_leaders":fetch},session_factory=maker).run_once()
    async with maker() as session:
        assert (await session.scalar(select(SyncJob).where(SyncJob.data_key==key))).state=="completed"


def test_team_back_links_to_all_and_original_payroll_page():
    from bot.keyboards.team import get_team_card_kb,TeamNavCallback
    kb=get_team_card_kb(1610612738,conference="East",origin_page=3)
    callbacks=[TeamNavCallback.unpack(b.callback_data) for row in kb.inline_keyboard for b in row]
    assert next(c for c in callbacks if c.action=="conf").conference=="All"
    assert next(c for c in callbacks if c.action=="payroll_rank").page==3


def test_box_origin_date_survives_pages_refresh_and_legacy_buttons():
    from bot.keyboards.scoreboard import get_box_score_kb,BoxScoreNavCallback,ScoreboardNavCallback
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
    from test_stats_only_publication import box, save_board
    from bot.services.sync_sources import align_box_with_scoreboard
    await save_board(maker, age=181)
    with pytest.raises(ValueError, match="phase reference is stale"):
        await align_box_with_scoreboard(box(), maker)
    async with maker() as session:
        job = await session.scalar(select(SyncJob))
        assert job.operation == "get_scoreboard"
        assert job.arguments == {"game_date": "2026-10-06"}
        assert job.priority == 100


@pytest.mark.asyncio
@pytest.mark.parametrize("age,played,local_only", [(0, False, True), (90000, False, False), (0, True, False)])
async def test_empty_leaders_require_fresh_zero_game_standings(maker, monkeypatch, age, played, local_only):
    from bot.schemas.team import LeagueStandingsDTO, TeamStandingEntryDTO
    from bot.schemas.leaders import LeagueLeadersDTO
    from bot.services.cache_service import CacheService
    from bot.services.source_observation import observe_response
    season = current_season()
    rows = [TeamStandingEntryDTO(team_id=tid, team_name="NBA", abbreviation="NBA",
                conference="East" if tid < 1610612752 else "West", rank=(tid-1610612737)%15+1,
                wins=int(played), losses=int(played), win_pct=.5 if played else 0)
            for tid in range(1610612737, 1610612767)]
    now = datetime.now(timezone.utc)-timedelta(seconds=age)
    board = LeagueStandingsDTO(season=season, east=rows[:15], west=rows[15:])
    async with maker() as session:
        await SyncRepository(session).publish(SnapshotInput(
            data_key=request_key("get_standings", {"season":season}), kind="get_standings",
            payload={"value":board.model_dump(mode="json")}, source="fixture", source_family="nba",
            source_version="test", fetched_at=now, fresh_until=now+timedelta(hours=18), coverage_status="complete"))
    async def upstream(*args, **kwargs):
        observe_response("nba_stats", {"leaders":[]})
        return LeagueLeadersDTO(season=season, categories={})
    from bot.services.league_leaders import LeagueLeadersService
    fetch = AsyncMock(side_effect=upstream)
    monkeypatch.setattr(LeagueLeadersService, "get", fetch)
    transport = SimpleNamespace(live_source_mode="stats_only", cache=CacheService())
    result = await source_handlers(transport, session_factory=maker)["get_league_leaders"]({"season":season})
    if local_only:
        fetch.assert_not_awaited()
        assert result.fetched_at==now
        assert all(not rows for rows in result.payload["value"]["categories"].values())
        assert result.payload["no_results_reference"]["snapshot_id"]
    else:
        fetch.assert_awaited_once()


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
