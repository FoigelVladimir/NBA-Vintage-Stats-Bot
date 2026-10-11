"""League team metrics are bounded, complete and never synthesized."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.services import team_stats_batch as service


def raw():
    return {"resultSets": [{"name": "LeagueDashTeamStats",
        "headers": ["TEAM_ID", "TEAM_NAME", "GP", "W", "L", "PACE", "OFF_RATING", "DEF_RATING", "NET_RATING"],
        "rowSet": [[pid, "NBA team", 2, 1, 1, 99.5, 110, 112, -2]
                   for pid in range(1610612737, 1610612767)]}]}


async def invoke(monkeypatch, data):
    baseline = raw()
    baseline["resultSets"][0]["headers"] = ["TEAM_ID", "TEAM_NAME", "GP", "W", "L", "PTS"]
    baseline["resultSets"][0]["rowSet"] = [row[:5] + [110] for row in data.get("resultSets", [{}])[0].get("rowSet", [])]
    endpoint = Mock(side_effect=lambda **kwargs: SimpleNamespace(get_dict=lambda:
        baseline if kwargs["measure_type_detailed_defense"] == "Base" else data))
    monkeypatch.setattr(service.leaguedashteamstats, "LeagueDashTeamStats", endpoint)
    async def execute(fetch):
        return fetch()
    result = await service.fetch_team_season_batch(SimpleNamespace(_proxy=None,
        _execute_with_resilience=execute), "2026-27")
    return result, endpoint


@pytest.mark.asyncio
async def test_two_official_batches_merge_without_invented_opponent_points(monkeypatch):
    result, endpoint = await invoke(monkeypatch, raw())
    assert len(result) == 30 and result[0].net_rating == -2
    assert result[0].pts_per_game == 110 and result[0].opp_pts_per_game is None
    assert result[0].ortg_rank is None
    assert endpoint.call_count == 2
    assert endpoint.call_args_list[0].kwargs["measure_type_detailed_defense"] == "Advanced"


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["missing", "duplicate", "invalid_id", "nan", "record", "fractional"])
async def test_invalid_coverage_or_metrics_rejected(monkeypatch, mutation):
    data = raw()
    rows = data["resultSets"][0]["rowSet"]
    if mutation == "missing": rows.pop()
    elif mutation == "duplicate": rows[1][0] = rows[0][0]
    elif mutation == "invalid_id": rows[0][0] = 42
    elif mutation == "nan": rows[0][5] = float("nan")
    elif mutation == "record": rows[0][2] = 3
    elif mutation == "fractional": rows[0][3] = 1.5
    with pytest.raises(ValueError):
        await invoke(monkeypatch, data)


@pytest.mark.asyncio
async def test_zero_games_not_published_as_observed_zero_metrics(monkeypatch):
    data = raw()
    for row in data["resultSets"][0]["rowSet"]:
        row[2:5] = [0, 0, 0]
    result, _ = await invoke(monkeypatch, data)
    assert all(team.is_preseason_empty and team.ortg is None for team in result)


@pytest.mark.asyncio
async def test_disagreeing_base_and_advanced_not_published(monkeypatch):
    advanced, basic = raw(), raw()
    basic["resultSets"][0]["headers"].append("PTS")
    for row in basic["resultSets"][0]["rowSet"]: row.append(110)
    basic["resultSets"][0]["rowSet"][0][2:5] = [3, 2, 1]
    monkeypatch.setattr(service.leaguedashteamstats, "LeagueDashTeamStats", lambda **kwargs:
        SimpleNamespace(get_dict=lambda: advanced if kwargs["measure_type_detailed_defense"] == "Advanced" else basic))
    async def execute(fetch): return fetch()
    with pytest.raises(ValueError, match="disagree"):
        await service.fetch_team_season_batch(SimpleNamespace(_proxy=None,
            _execute_with_resilience=execute), "2026-27")


@pytest.mark.asyncio
async def test_empty_league_requires_confirmed_zero_game_team_identities(monkeypatch):
    from bot.schemas.team import TeamAdvancedStatsDTO
    data=raw();data["resultSets"][0]["rowSet"]=[]
    monkeypatch.setattr(service.leaguedashteamstats,"LeagueDashTeamStats",lambda **kwargs:
        SimpleNamespace(get_dict=lambda:data))
    async def execute(fetch):return fetch()
    transport=SimpleNamespace(_proxy=None,_execute_with_resilience=execute)
    with pytest.raises(ValueError,match="coverage"):
        await service.fetch_team_season_batch(transport,"2026-27")
    teams=tuple(TeamAdvancedStatsDTO(team_id=tid,team_name="NBA",season="2026-27",
        is_preseason_empty=True) for tid in range(1610612737,1610612767))
    result=await service.fetch_team_season_batch(transport,"2026-27",empty_teams=teams)
    assert len(result)==30 and all(team.ortg is None and team.pts_per_game is None for team in result)
