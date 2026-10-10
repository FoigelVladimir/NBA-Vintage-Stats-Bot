"""Offline official game-window contract and failure preservation checks."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.services import player_game_batch as service


def raw(row=None):
    row = row or dict(PLAYER_ID=2544, TEAM_ID=1610612747, GAME_ID="0022600001",
        GAME_DATE="2026-10-22T00:00:00", MATCHUP="LAL vs. GSW", WL="W", MIN=32.5,
        PTS=25, REB=7, AST=9, FGM=9, FGA=17, FG3M=2, FG3A=5, FTM=5, FTA=6)
    return {"resultSets": [{"name": "PlayerGameLogs", "headers": list(row), "rowSet": [list(row.values())]}]}


async def invoke(monkeypatch, data, **kwargs):
    endpoint = Mock(return_value=SimpleNamespace(get_dict=lambda: data))
    monkeypatch.setattr(service.playergamelogs, "PlayerGameLogs", endpoint)
    async def execute(fetch):
        return fetch()
    result = await service.fetch_player_game_batch(SimpleNamespace(_proxy=None,
        _execute_with_resilience=execute), "2026-27", "Regular Season",
        kwargs.get("date_from", "2026-10-22"), kwargs.get("date_to", "2026-10-24"))
    return result, endpoint


@pytest.mark.asyncio
async def test_one_league_request_preserves_unknown_and_minutes(monkeypatch):
    batch, endpoint = await invoke(monkeypatch, raw())
    row = batch.rows[0]
    assert row.statistics["seconds"] == 1950
    assert row.entry.stl is None and row.statistics["blk"] is None
    assert row.entry.game_date == "2026-10-22" and row.entry.season_id == "2026-27"
    assert row.entry.wl == "W" and row.entry.pts == 25
    endpoint.assert_called_once()
    assert endpoint.call_args.kwargs["player_id_nullable"] == ""
    assert endpoint.call_args.kwargs["date_from_nullable"] == "10/22/2026"


@pytest.mark.asyncio
@pytest.mark.parametrize("field,value", [("GAME_ID", "0012600001"), ("GAME_ID", "0022500001"),
    ("GAME_DATE", "2026-10-25"), ("PLAYER_ID", 0), ("TEAM_ID", 42), ("PTS", -1),
    ("PTS", float("nan")), ("PTS", 2.5), ("MIN", -2), ("MIN", "2:75"), ("FGM", 99)])
async def test_rejects_malformed_row(monkeypatch, field, value):
    data = raw()
    table = data["resultSets"][0]
    table["rowSet"][0][table["headers"].index(field)] = value
    with pytest.raises(ValueError):
        await invoke(monkeypatch, data)


@pytest.mark.asyncio
async def test_zero_minutes_excluded_and_empty_valid(monkeypatch):
    data = raw()
    table = data["resultSets"][0]
    table["rowSet"][0][table["headers"].index("MIN")] = 0
    result, _ = await invoke(monkeypatch, data)
    assert result.rows == []
    data["resultSets"][0]["rowSet"] = []
    result, _ = await invoke(monkeypatch, data)
    assert result.rows == []


@pytest.mark.asyncio
async def test_duplicate_game_and_missing_table_rejected(monkeypatch):
    data = raw()
    data["resultSets"][0]["rowSet"] *= 2
    with pytest.raises(ValueError):
        await invoke(monkeypatch, data)
    with pytest.raises(ValueError):
        await invoke(monkeypatch, {})


@pytest.mark.asyncio
async def test_window_bounded_before_transport(monkeypatch):
    with pytest.raises(ValueError):
        await invoke(monkeypatch, raw(), date_to="2026-10-29")


@pytest.mark.asyncio
async def test_transport_failure_propagates():
    async def execute(fetch):
        raise TimeoutError("offline simulated timeout")
    with pytest.raises(TimeoutError):
        await service.fetch_player_game_batch(SimpleNamespace(_proxy=None,
            _execute_with_resilience=execute), "2026-27", "Regular Season", "2026-10-22", "2026-10-23")


@pytest.mark.asyncio
async def test_preserves_seconds_and_nulls_in_playoffs(monkeypatch):
    data = raw(dict(PLAYER_ID=2544, TEAM_ID=1610612747, GAME_ID="0042600001",
        GAME_DATE="2027-04-22", MATCHUP="LAL @ GSW", WL="L", MIN="2:30", PTS=None))
    endpoint = Mock(return_value=SimpleNamespace(get_dict=lambda: data))
    monkeypatch.setattr(service.playergamelogs, "PlayerGameLogs", endpoint)
    async def execute(fetch): return fetch()
    result = await service.fetch_player_game_batch(SimpleNamespace(_proxy=None,
        _execute_with_resilience=execute), "2026-27", "Playoffs", "2027-04-22", "2027-04-22")
    assert result.rows[0].statistics["seconds"] == 150
    assert result.rows[0].entry.pts is None and result.rows[0].entry.game_badge == "🏆 ПО"
