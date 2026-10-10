"""Current official batch/career truth and preservation of missing statistics."""
from unittest.mock import AsyncMock

import pytest

from bot.services.active_career_source import parse_career_totals
from bot.services.active_advanced_batch import fetch_active_advanced_batch


def career():
    headers = ["PLAYER_ID", "GP", "PTS", "REB", "AST", "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA"]
    return {"resultSets": [{"name": "CareerTotalsRegularSeason", "headers": headers,
                            "rowSet": [[42, 10, 123, 60, 30, 40, 80, 0, 0, 43, 50]]}]}


def test_career_totals_use_shooting_attempts_and_regular_season():
    raw = career()
    raw["resultSets"].append({"name":"CareerTotalsPostSeason", "headers":[], "rowSet":[]})
    value = parse_career_totals(raw,42)
    assert value.gp_total == 10 and value.pts_per_game == 12.3
    assert value.fg_pct == .5 and value.fg3_pct is None
    assert value.min_total is None and value.stl_total is None


@pytest.mark.parametrize("column,value", [("PLAYER_ID",43),("GP",-1),("FGA",39),("PTS",None),("GP",True)])
def test_career_rejects_wrong_identity_or_invalid_totals(column,value):
    raw = career(); table = raw["resultSets"][0]
    table["rowSet"][0][table["headers"].index(column)] = value
    with pytest.raises(ValueError): parse_career_totals(raw,42)


@pytest.mark.asyncio
async def test_advanced_single_batch_preserves_super_unit_shooting(monkeypatch):
    from nba_api.stats.endpoints import leaguedashplayerstats
    transport = type("Transport", (), {"_proxy":None})()
    transport._execute_with_resilience = AsyncMock(return_value={"resultSets":[{
        "name":"LeagueDashPlayerStats", "headers":["PLAYER_ID","GP","TS_PCT","EFG_PCT","USG_PCT"],
        "rowSet":[[42,1,1.5,1.5,.1], [43,0,0,0,0]]}]})
    value = await fetch_active_advanced_batch(transport,"2026-27")
    assert set(value) == {42} and value[42].ts_pct == 1.5 and value[42].efg_pct == 1.5
    assert value[42].off_rating is None
    transport._execute_with_resilience.assert_awaited_once()
