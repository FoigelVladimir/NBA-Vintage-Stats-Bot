import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from bot.database.repositories.sync import SyncRepository
from bot.services.local_stats_provider import LocalStatsProvider
from bot.schemas.stats import PlayerSeasonStatsDTO
from bot.services import shared_reads
from bot.services.screen_data_status import note_read, screen_reads


@pytest.mark.asyncio
async def test_enriched_getter_shares_once_and_keeps_independent_graphs_and_evidence(monkeypatch):
    provider = LocalStatsProvider()
    source = PlayerSeasonStatsDTO(season="2015-16", traded_teams=["A"])
    started, finish = asyncio.Event(), asyncio.Event()
    copies = []
    original = shared_reads.copy_screen_value

    def copied(value):
        copies.append(value)
        return original(value)

    async def read(*args, **kwargs):
        started.set()
        await finish.wait()
        note_read(error_code="source")
        return source

    from bot.database import season_benchmarks
    monkeypatch.setattr(season_benchmarks, "get_season_context", lambda *args: {"benchmarks": {"PTS": {"league": 10}}})
    monkeypatch.setattr(provider, "_read_observation", read)
    monkeypatch.setattr(shared_reads, "copy_screen_value", copied)

    async def screen():
        token = screen_reads.set(())
        try:
            value = await provider.get_current_season_stats(2544)
            return value, screen_reads.get()
        finally:
            screen_reads.reset(token)

    tasks = [asyncio.create_task(screen()) for _ in range(5)]
    await started.wait()
    await asyncio.sleep(0)
    finish.set()
    values = await asyncio.gather(*tasks)
    assert len(copies) == 5
    values[0][0].benchmarks["PTS"]["league"] = 99
    values[0][0].traded_teams.append("B")
    assert values[1][0].benchmarks["PTS"]["league"] == 10 and source.traded_teams == ["A"]
    assert all(len(evidence) == 1 and evidence[0][-1] == "source" for _, evidence in values)
    copies.clear()
    assert (await provider._read("get_current_season_stats", {"player_id": 2544})).traded_teams == ["A"]
    assert len(copies) == 1  # Direct/leaf _read still owns its result.


@pytest.mark.asyncio
async def test_game_date_shares_pending_lookup_but_observes_next_value(monkeypatch):
    @asynccontextmanager
    async def sessions():
        yield object()

    provider = LocalStatsProvider(session_factory=sessions)
    started, finish = asyncio.Event(), asyncio.Event()
    current = ["2026-10-14"]
    calls = []

    async def lookup(self, game_id):
        calls.append(game_id)
        started.set()
        await finish.wait()
        return SimpleNamespace(payload={"value": {"date_str": current[0]}})

    monkeypatch.setattr(SyncRepository, "scoreboard_for_game", lookup)
    tasks = [asyncio.create_task(provider.get_game_date("0022600001")) for _ in range(10)]
    await started.wait()
    await asyncio.sleep(0)
    finish.set()
    assert await asyncio.gather(*tasks) == ["2026-10-14"]*10 and len(calls) == 1
    current[0] = "2026-10-15"
    assert await provider.get_game_date("0022600001") == "2026-10-15" and len(calls) == 2
