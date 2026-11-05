"""Pilot response preparation on local historical data, without Telegram IO."""
import asyncio
import math
import time
import pytest
from bot.services.local_stats_provider import LocalStatsProvider
from bot.presentation.grid_formatter import format_playoffs_summary_view, format_all_star_summary_view
from bot.teams.handlers import format_standings_text


@pytest.mark.asyncio
async def test_twenty_simultaneous_historical_responses_p95(record_property, production_writer):
    provider = LocalStatsProvider()
    # main.on_startup corroborates identities before polling/READY. Measure
    # response preparation in that same ready state, independently of test order.
    from bot.database.archive_identity import fingerprint_links
    from bot.database.session import get_database_file_path
    database = get_database_file_path()
    if database is not None:
        await asyncio.to_thread(fingerprint_links, str(database.resolve()))
    record_property('identity_cache_prewarmed', True)

    async def prepare(number):
        started = time.perf_counter()
        case = number % 5
        if case == 0:
            value = await provider.get_standings('1946-47')
            rendered = format_standings_text('East', value)
        elif case == 1:
            value = await provider.get_playoffs_summary('2015-16')
            rendered = format_playoffs_summary_view(value, 'all')
        elif case == 2:
            value = await provider.get_all_star_game_summary('1997-98')
            rendered = format_all_star_summary_view(value, '1997-98')
        elif case == 3:
            value = await provider.get_career_stats(2544)
            rendered = value.model_dump_json()
        else:
            value = await provider.get_advanced_stats(201939, '2015-16')
            rendered = value.model_dump_json()
        assert rendered
        return time.perf_counter() - started

    elapsed = await asyncio.gather(*(prepare(number) for number in range(20)))
    p95 = sorted(elapsed)[math.ceil(.95 * len(elapsed)) - 1]
    record_property('historical_requests', len(elapsed))
    record_property('preparation_p95_seconds', round(p95, 4))
    assert p95 < 2, f'Historical response preparation p95={p95:.3f}s'
