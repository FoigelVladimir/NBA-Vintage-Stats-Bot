"""Regressions for missing data, season evidence and concurrent screen requests."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from bot.analytics.feature_extractor import FeatureExtractor
from bot.players.handlers import format_advanced_stats, format_career_view, handle_player_nav_callback
from bot.teams.handlers import callback_team_roster
import bot.players.handlers as player
import bot.teams.handlers as team
from bot.handlers import screen_request as requests
from bot.players.keyboards import PlayerNavCallback
from bot.teams.keyboards import TeamNavCallback
from bot.schemas.stats import PlayerAdvancedStatsDTO, PlayerBioDTO, PlayerCareerStatsDTO, PlayerSeasonStatsDTO
from bot.schemas.team import TeamRosterDTO
from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.official_analytics_service import OfficialAnalyticsService


@pytest.fixture
def bio():
    return PlayerBioDTO(player_id=1, name="Example", is_active=False, photo_url="https://example.com/player.png")


def payload(row):
    return {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": list(row), "rowSet": [list(row.values())]}]}


def callback(message=None):
    message = message or SimpleNamespace(chat=SimpleNamespace(id=123), message_id=12, photo=None,
                                         edit_text=AsyncMock(), edit_caption=AsyncMock(), answer=AsyncMock())
    return SimpleNamespace(message=message, answer=AsyncMock(), data="example", from_user=SimpleNamespace(id=1))


def test_no_dummy_advanced_season(bio):
    text = format_advanced_stats(bio, PlayerAdvancedStatsDTO())
    assert "Период неизвестен" in text
    assert "2024-25" not in text
    metrics = FeatureExtractor.extract_available_metrics(None)
    assert all(value is None for value in metrics.model_dump().values())


def test_partial_metrics_and_observed_zero():
    season = PlayerSeasonStatsDTO(season="2026-27", pts_per_game=0, fga_per_game=10, fta_per_game=0,
                                  stl_per_game=0, blk_per_game=0)
    metrics = FeatureExtractor.extract_available_metrics(season)
    assert metrics.true_shooting_pct == 0
    assert metrics.stocks_per_game == 0
    assert metrics.free_throw_attempt_rate == 0
    assert metrics.effective_fg_pct is None
    assert metrics.game_score is None
    assert metrics.usage_pct is None
    assert FeatureExtractor.extract_available_metrics(PlayerSeasonStatsDTO(season="2026-27", fga_per_game=0, fta_per_game=0)).true_shooting_pct is None


def test_complete_metrics_and_period_match():
    season = PlayerSeasonStatsDTO(season="2024-25", pts_per_game=20, fgm_per_game=7, fga_per_game=15,
                                  fg3m_per_game=2, fg3a_per_game=5, ftm_per_game=4, fta_per_game=5,
                                  oreb_per_game=1, dreb_per_game=4, stl_per_game=1, ast_per_game=5,
                                  blk_per_game=1, pf_per_game=2, tov_per_game=2)
    metrics = FeatureExtractor.extract_available_metrics(season, PlayerAdvancedStatsDTO(season="2020-21", ts_pct=.9, usg_pct=40))
    assert metrics.true_shooting_pct == round(20 / (2 * (15 + .44 * 5)), 3)
    assert metrics.effective_fg_pct == round(8 / 15, 3)
    assert metrics.game_score == FeatureExtractor.calculate_game_score(20, 7, 15, 4, 5, 1, 4, 1, 5, 1, 2, 2)
    assert metrics.usage_pct is None


def test_adapter_marks_missing_inputs_and_preserves_zero():
    season = NBAApiAdapter._build_season_stats_dto({"SEASON_ID": "2024-25", "GP": 10, "PTS": 10,
                                                    "STL": 0, "BLK": 0, "TOV": 1})
    metrics = FeatureExtractor.extract_available_metrics(season)
    assert "ast_per_game" not in season.available_fields
    assert metrics.ast_to_tov_ratio is None
    assert metrics.stocks_per_game == 0


def test_career_confirmed_zero_percentage_is_visible(bio):
    career = PlayerCareerStatsDTO(gp_total=3, fg_pct=0, stl_total=0, blk_total=0, min_total=10,
                                 stl_per_game=0, blk_per_game=0, min_per_game=3.3)
    assert "Точность бросков (FG%): <b>0.0%</b>" in format_career_view(bio, career)


def test_old_era_metrics_are_not_invented():
    metrics = FeatureExtractor.extract_available_metrics(PlayerSeasonStatsDTO(season="1961-62", stl_per_game=0, blk_per_game=0),
        PlayerAdvancedStatsDTO(season="1961-62", efg_pct=.5, usg_pct=30, plus_minus_per_game=2))
    assert metrics.stocks_per_game is None
    assert metrics.effective_fg_pct is None
    assert metrics.usage_pct is None
    assert metrics.plus_minus_per_game is None


@pytest.mark.asyncio
@pytest.mark.parametrize("row, expected", [
    ({"GP": 10, "PTS": 100}, None),
    ({"GP": 10, "PTS": 100, "MIN": 0, "STL": 0, "BLK": 0, "FGA": 0}, None),
    ({"GP": 10, "PTS": 100, "MIN": 200, "STL": 0, "BLK": 0, "FGA": 50}, 0),
])
async def test_career_unknown_and_real_zero(monkeypatch, row, expected, bio):
    from bot.services.local_stats_provider import local_career_dto
    row = dict(row, REB=2, AST=3)
    career = local_career_dto({'gp_career': row['GP'], 'pts_career': row['PTS'],
        'reb_career': 2, 'ast_career': 3, 'career_payload': payload(row)})
    assert career.stl_total == expected
    assert career.blk_total == expected
    text = format_career_view(bio, career)
    assert ("Перехваты (STL): <b>—</b>" in text) == (expected is None)
    if expected is not None:
        assert career.min_total == 200
        assert career.stl_per_game == 0


@pytest.mark.asyncio
async def test_roster_unconfirmed_bindings_are_not_used(monkeypatch, test_session_maker):
    from bot.database import session as database
    monkeypatch.setattr(database, "get_session", test_session_maker)
    adapter = NBAApiAdapter()
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={}))
    roster = await adapter.get_team_roster(1610612738)
    assert not roster.data_available
    assert roster.players == []


@pytest.mark.asyncio
@pytest.mark.parametrize("rows", [[], [[42, "Example", None, 0, "2026-27"]]])
async def test_roster_confirmed_empty_or_complete(monkeypatch, rows, test_session_maker):
    from bot.database import session as database
    monkeypatch.setattr(database, "get_session", test_session_maker)
    adapter = NBAApiAdapter()
    response = {"resultSets": [{"name": "CommonTeamRoster", "headers": ["PLAYER_ID", "PLAYER", "EXP", "NUM", "SEASON"], "rowSet": rows}]}
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value=response))
    roster = await adapter.get_team_roster(1610612738)
    if rows:
        assert roster.data_available and roster.source == "nba_api"
        assert roster.fetched_at is not None
        assert roster.players[0].experience == "N/A"
    else:
        assert not roster.data_available
        assert roster.players == []


@pytest.mark.asyncio
async def test_unavailable_roster_ui_is_not_zero_claim(monkeypatch):
    requests._screens.clear()
    cb = callback()
    monkeypatch.setattr(team, "stats_provider", SimpleNamespace(get_team_roster=AsyncMock(return_value=TeamRosterDTO(
        team_id=1610612738, team_name="Boston", season="2026-27", data_available=False))))
    repo = SimpleNamespace(get_by_id=AsyncMock(return_value=SimpleNamespace(full_name="Boston", conference="East")))
    await callback_team_roster(cb, TeamNavCallback(action="roster", team_id=1610612738, conference="East"), repo)
    final = cb.message.edit_text.call_args.kwargs
    assert "Состав пока недоступен" in final["text"]
    assert "заявке: <b>0" not in final["text"]
    assert final["reply_markup"].inline_keyboard[0][0].text == "🔄 Повторить"


@pytest.mark.asyncio
@pytest.mark.parametrize("guarded", [False, True])
async def test_late_screen_result_and_duplicate_are_suppressed(guarded):
    requests._screens.clear()
    started, release = asyncio.Event(), asyncio.Event()
    called = 0
    @requests.screen_request
    async def handler(cb, callback_data):
        nonlocal called
        called += 1
        if callback_data.action == "career":
            started.set()
            await release.wait()
        await requests.edit(cb, callback_data.action, None)
    cb = callback()
    handler = handler if guarded else handler.__wrapped__
    old_data = PlayerNavCallback(action="career", player_id=1)
    old = asyncio.create_task(handler(cb, old_data))
    await started.wait()
    if guarded:
        await handler(cb, old_data)
        assert called == 1
    await handler(cb, PlayerNavCallback(action="current", player_id=1))
    release.set()
    await old
    assert cb.message.edit_text.call_args.kwargs["text"] == ("current" if guarded else "career")


@pytest.mark.asyncio
async def test_wrong_season_roster_is_rejected(monkeypatch):
    adapter = NBAApiAdapter()
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={"resultSets": [{
        "name": "CommonTeamRoster", "headers": ["PLAYER_ID", "PLAYER", "SEASON"], "rowSet": [[42, "Example", "2020-21"]]}]}))
    assert not (await adapter.get_team_roster(1610612738)).data_available


@pytest.mark.asyncio
async def test_stale_roster_has_source_and_original_date(monkeypatch):
    adapter = NBAApiAdapter()
    timestamp = datetime(2026, 10, 1, tzinfo=timezone.utc)
    snapshot = TeamRosterDTO(team_id=1610612738, team_name="Boston", season="2026-27", source="nba_api", fetched_at=timestamp)
    await adapter.cache.set("stats:team:1610612738:roster", snapshot.model_dump(), ttl=-1)
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={}))
    roster = await adapter.get_team_roster(1610612738)
    assert roster.is_stale
    assert roster.fetched_at == timestamp
    assert roster.season == "2026-27"


@pytest.mark.asyncio
async def test_cache_without_season_evidence_is_not_a_roster(monkeypatch):
    adapter = NBAApiAdapter()
    await adapter.cache.set("stats:team:1610612738:roster", TeamRosterDTO(team_id=1610612738, team_name="Boston", season="2026-27").model_dump())
    monkeypatch.setattr(adapter, "_execute_with_resilience", AsyncMock(return_value={}))
    from bot.database.repositories.season_roster import SeasonRosterRepository
    monkeypatch.setattr(SeasonRosterRepository, "get_latest_snapshot", AsyncMock(return_value=None))
    assert not (await adapter.get_team_roster(1610612738)).data_available


@pytest.mark.asyncio
async def test_timeout_finishes_loading_with_retry(monkeypatch):
    requests._screens.clear()
    monkeypatch.setattr(requests, "REQUEST_TIMEOUT", .01)
    @requests.screen_request
    async def handler(cb, callback_data):
        await asyncio.Event().wait()
    cb = callback()
    await handler(cb, PlayerNavCallback(action="career", player_id=1))
    final = cb.message.edit_text.call_args.kwargs
    assert "Не удалось загрузить" in final["text"]
    assert final["reply_markup"].inline_keyboard[0][0].text == "🔄 Повторить"


@pytest.mark.asyncio
async def test_fast_screen_cancels_timer_without_creating_loading_task(monkeypatch):
    requests._screens.clear()
    monkeypatch.setattr(requests, 'LOADING_DELAY', .01)
    tasks = []
    original = asyncio.create_task
    def counted(coroutine, *args, **kwargs):
        tasks.append(coroutine)
        return original(coroutine, *args, **kwargs)
    monkeypatch.setattr(requests.asyncio, 'create_task', counted)
    @requests.screen_request
    async def handler(cb, callback_data):
        await requests.edit(cb, 'готово', None)
    cb = callback()
    await handler(cb, PlayerNavCallback(action='career', player_id=1))
    await asyncio.sleep(.02)
    assert not tasks
    assert cb.answer.await_count == 1 and cb.message.edit_text.await_count == 1
    assert cb.message.edit_text.call_args.kwargs['text'] == 'готово'


@pytest.mark.asyncio
async def test_slow_response_has_loading_then_result(monkeypatch):
    requests._screens.clear()
    monkeypatch.setattr(requests, "LOADING_DELAY", 0)
    started, release = asyncio.Event(), asyncio.Event()
    @requests.screen_request
    async def handler(cb, callback_data):
        started.set()
        await release.wait()
        await requests.edit(cb, "готово", None)
    cb = callback()
    task = asyncio.create_task(handler(cb, PlayerNavCallback(action="career", player_id=1)))
    await started.wait()
    await asyncio.sleep(.01)
    assert cb.answer.await_count == 1
    assert "Загружаю" in cb.message.edit_text.call_args.kwargs["text"]
    release.set()
    await task
    assert cb.message.edit_text.call_args.kwargs["text"] == "готово"


@pytest.mark.asyncio
async def test_compare_does_not_mix_advanced_period(monkeypatch, bio):
    provider = SimpleNamespace(get_player_bio=AsyncMock(return_value=bio),
                               get_season_detail=AsyncMock(return_value=PlayerSeasonStatsDTO(season="2010-11", pts_per_game=5, reb_per_game=3, ast_per_game=1)),
                               get_advanced_stats=AsyncMock(return_value=PlayerAdvancedStatsDTO(season="2026-27", usg_pct=30, plus_minus_per_game=2, on_off_differential=3)))
    result = await OfficialAnalyticsService(provider).build_compare_payload(1, 2, compare_mode="season", season1="2010-11", season2="2010-11")
    assert result.player_1.stl is None
    assert result.player_1.usage_pct is None
    assert result.player_1.plus_minus is None
    assert result.player_1.on_off_diff is None


@pytest.mark.asyncio
async def test_requests_are_bounded_and_back_navigation_remains_available():
    requests._screens.clear()
    release = asyncio.Event()
    count = 0
    @requests.screen_request
    async def handler(cb, callback_data):
        nonlocal count
        count += 1
        if callback_data.action == "card":
            await release.wait()
        else:
            await requests.edit(cb, "меню", None)
    cb = callback()
    tasks = [asyncio.create_task(handler(cb, PlayerNavCallback(action="card", player_id=i))) for i in (1, 2, 3)]
    await asyncio.sleep(.01)
    await handler(cb, PlayerNavCallback(action="card", player_id=4))
    assert count == 3
    await handler(cb, PlayerNavCallback(action="menu", player_id=1))
    assert cb.message.edit_text.call_args.kwargs["text"] == "меню"
    release.set()
    await asyncio.gather(*tasks)
    assert count == 4


@pytest.mark.asyncio
async def test_retired_advanced_uses_observed_period(monkeypatch, bio):
    requests._screens.clear()
    provider = SimpleNamespace(get_player_bio=AsyncMock(return_value=bio),
                               get_current_season_stats=AsyncMock(return_value=PlayerSeasonStatsDTO(season="2010-11")),
                               get_season_detail=AsyncMock(return_value=PlayerSeasonStatsDTO(season="2010-11")),
                               get_advanced_stats=AsyncMock(return_value=PlayerAdvancedStatsDTO(season="2010-11", ts_pct=.5)))
    monkeypatch.setattr(player, "stats_provider", provider)
    cb = callback()
    await handle_player_nav_callback(cb, PlayerNavCallback(action="advanced", player_id=1))
    assert "2010-11" in cb.message.edit_text.call_args.kwargs["text"]
    await handle_player_nav_callback(cb, PlayerNavCallback(action="season_detail", player_id=1, sub_key="2010-11", page=2))
    assert "50%" in cb.message.edit_text.call_args.kwargs["text"]
