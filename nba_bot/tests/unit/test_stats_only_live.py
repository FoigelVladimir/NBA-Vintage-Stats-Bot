"""Stats admission, source identity and zero automatic CDN traffic."""
import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock

import pytest
import requests

from bot.services.nba_api_adapter import NBAApiAdapter
from bot.services.request_budget import PriorityRequestGate, RefreshBudget, refresh_budget
from bot.services.source_policy import SourceBackpressure
from bot.live.stats_scoreboard import parse_stats_board, StatsLiveClient


def board(status=2):
    return {"scoreboard": {"gameDate": "2026-10-10", "games": [{"gameId": "0012600033",
        "gameStatus": status, "gameStatusText": "Q2 04:12", "period": 2,
        "homeTeam": {"teamId": 1610612757, "teamCity": "Portland", "teamName": "Trail Blazers", "teamTricode": "POR", "score": 48},
        "awayTeam": {"teamId": 1610612744, "teamCity": "Golden State", "teamName": "Warriors", "teamTricode": "GSW", "score": 42}}]}}


@pytest.mark.asyncio
async def test_stats_scoreboard_never_calls_cdn_or_per_game_fallback(monkeypatch):
    adapter = NBAApiAdapter(live_source_mode="stats_only")
    adapter._min_request_interval = 0
    monkeypatch.setattr(StatsLiveClient, "fetch", Mock(return_value=board()))
    adapter._fetch_cdn_live_scoreboard = AsyncMock(side_effect=AssertionError("CDN forbidden"))
    adapter._fetch_box_score_team_pts = AsyncMock(side_effect=AssertionError("per-game request forbidden"))
    result = await adapter.get_scoreboard("2026-10-10")
    assert result.games[0].status.value == "live"
    assert result.games[0].home_score == 48
    adapter._fetch_cdn_live_scoreboard.assert_not_awaited()
    adapter._fetch_box_score_team_pts.assert_not_awaited()


@pytest.mark.parametrize("mutation", ["date", "teams", "duplicates", "status"])
def test_stats_rejects_wrong_or_ambiguous_board(mutation):
    data = board()
    if mutation == "date": data["scoreboard"]["gameDate"] = "2026-10-09"
    if mutation == "teams": data["scoreboard"]["games"][0]["awayTeam"]["teamId"] = 1610612757
    if mutation == "duplicates": data["scoreboard"]["games"] *= 2
    if mutation == "status": data["scoreboard"]["games"][0]["gameStatus"] = 0
    with pytest.raises(ValueError): parse_stats_board(data, "2026-10-10")


def test_scheduled_scores_are_unknown_and_empty_day_is_valid():
    assert parse_stats_board(board(1), "2026-10-10").games[0].home_score is None
    assert parse_stats_board({"scoreboard": {"gameDate": "2026-10-10", "games": []}}, "2026-10-10").games == []


@pytest.mark.asyncio
async def test_boxscore_stats_mode_never_calls_cdn():
    from bot.schemas.scoreboard import GameBoxScoreDTO, TeamBoxScoreDTO
    adapter = NBAApiAdapter(live_source_mode="stats_only")
    adapter.cache.get = AsyncMock(return_value=None)
    adapter.cache.set = AsyncMock()
    adapter._fetch_cdn_live_box_score = AsyncMock(side_effect=AssertionError("CDN forbidden"))
    adapter._fetch_traditional_box_score = AsyncMock(side_effect=AssertionError("Stats box forbidden"))
    adapter._fetch_nba_web_box_score = AsyncMock(return_value=GameBoxScoreDTO(
        game_id="0012600033", game_date="", status="scheduled",
        home_team=TeamBoxScoreDTO(game_id="0012600033", team_id=1610612757, team_name="Portland", team_tri="POR", is_home=True, total_score=0),
        away_team=TeamBoxScoreDTO(game_id="0012600033", team_id=1610612744, team_name="Warriors", team_tri="GSW", is_home=False, total_score=0)))
    assert (await adapter.get_game_box_score("0012600033")).game_date == ""
    adapter._fetch_cdn_live_box_score.assert_not_awaited()
    adapter._fetch_traditional_box_score.assert_not_awaited()
    adapter._fetch_nba_web_box_score.assert_awaited_once()


@pytest.mark.asyncio
async def test_refresh_network_budget_shared_across_endpoint_fallbacks():
    adapter = NBAApiAdapter(live_source_mode="stats_only")
    adapter._min_request_interval = 0
    operation = Mock(return_value={})
    token = refresh_budget.set(RefreshBudget())
    try:
        for _ in range(3): await adapter._execute_with_resilience(operation)
        with pytest.raises(Exception, match="budget exhausted"):
            await adapter._execute_with_resilience(operation)
    finally: refresh_budget.reset(token)
    assert operation.call_count == 3


@pytest.mark.asyncio
async def test_403_does_not_rotate_proxy_or_retry():
    adapter = NBAApiAdapter(live_source_mode="stats_only")
    adapter._min_request_interval = 0
    adapter._proxies = ["proxy-one", "proxy-two"]
    adapter._proxy = "proxy-one"
    response = requests.Response(); response.status_code = 403
    operation = Mock(side_effect=requests.HTTPError(response=response))
    with pytest.raises(SourceBackpressure) as first: await adapter._execute_with_resilience(operation)
    assert first.value.status == 403 and first.value.attempted
    with pytest.raises(SourceBackpressure) as second: await adapter._execute_with_resilience(operation)
    assert second.value.status == 403 and not second.value.attempted
    assert operation.call_count == 1 and adapter._proxy == "proxy-one"


@pytest.mark.asyncio
async def test_priority_gate_admits_live_before_waiting_batch_and_cancellation():
    gate = PriorityRequestGate(); entered = asyncio.Event(); release = asyncio.Event(); order = []
    async def run(name, priority, hold=False):
        token = refresh_budget.set(RefreshBudget(priority=priority))
        try:
            async with gate.acquire(0):
                order.append(name)
                if hold: entered.set(); await release.wait()
        finally: refresh_budget.reset(token)
    first = asyncio.create_task(run("inflight", 5, True)); await entered.wait()
    batch = asyncio.create_task(run("batch", 5)); live = asyncio.create_task(run("live", 100))
    cancelled = asyncio.create_task(run("cancelled", 50))
    await asyncio.sleep(0); cancelled.cancel(); await asyncio.gather(cancelled, return_exceptions=True)
    release.set(); await asyncio.gather(first, batch, live)
    assert order == ["inflight", "live", "batch"]


def test_every_screen_operation_has_background_policy():
    from bot.services.coverage_schedule import coverage_registry
    from bot.services.local_stats_provider import RESULT_TYPES
    assert set(coverage_registry()) == set(RESULT_TYPES)


@pytest.mark.asyncio
async def test_v2_box_fallback_preserves_http_backpressure():
    adapter = NBAApiAdapter(live_source_mode="stats_only")
    adapter._execute_with_resilience = AsyncMock(side_effect=[{}, SourceBackpressure(429,120)])
    with pytest.raises(SourceBackpressure) as caught:
        await adapter._fetch_traditional_box_score("0012600033")
    assert caught.value.status == 429 and caught.value.retry_seconds == 120
    assert adapter._execute_with_resilience.await_count == 2
