import asyncio

import pytest

from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.screen_data_status import note_read, screen_reads
from tests.conftest import MockStatsProvider


@pytest.mark.asyncio
async def test_comparison_pending_ownership_cancellation_freshness_and_evidence():
    class Provider(MockStatsProvider):
        def __init__(self):
            super().__init__()
            self.calls = 0
            self.started = asyncio.Event()
            self.finish = asyncio.Event()

        async def get_player_bio(self, player_id):
            self.calls += 1
            if self.calls == 2:
                self.started.set()
            await self.finish.wait()
            note_read(error_code=str(player_id))
            return await super().get_player_bio(player_id)

    provider = Provider()
    analytics = OfficialAnalyticsService(provider)

    async def screen(number):
        token = screen_reads.set(())
        try:
            note_read(error_code=f"own:{number}")
            result = await analytics.build_compare_payload(2544, 201939, compare_mode="career")
            return result, screen_reads.get()
        finally:
            screen_reads.reset(token)

    tasks = [asyncio.create_task(screen(index)) for index in range(3)]
    await asyncio.wait_for(provider.started.wait(), 2)
    tasks[0].cancel()
    provider.finish.set()
    results = await asyncio.gather(*tasks, return_exceptions=True)
    assert isinstance(results[0], asyncio.CancelledError)
    assert provider.calls == 2
    first, second = results[1][0], results[2][0]
    assert first == second and first is not second
    first.player_1.benchmarks["mutated"] = {"league": 7}
    assert "mutated" not in second.player_1.benchmarks
    for index in (1, 2):
        assert [value[-1] for value in results[index][1]] == [f"own:{index}", "2544", "201939"]
    assert not analytics._shared_reads.pending
    third, _ = await screen(3)
    assert provider.calls == 4
    assert "mutated" not in third.player_1.benchmarks
