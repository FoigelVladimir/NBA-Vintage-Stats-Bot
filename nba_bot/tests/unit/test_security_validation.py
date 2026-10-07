"""Reject malicious parameters before readers, writers, and transport."""
from unittest.mock import AsyncMock, Mock
import pytest
from bot.security.validation import InvalidRequest, day, season, integer, game
from bot.security.callbacks import validate_raw_callback
from bot.middlewares.validation import InputValidationMiddleware
from bot.services.local_stats_provider import LocalStatsProvider
from bot.services.nba_api_adapter import NBAApiAdapter
from tests.conftest import create_mock_callback


@pytest.mark.parametrize('value', ['2026-02-30', '2026-2-01', '2026-01-01x', '２０２６-01-01', '', "x' OR 1=1--"])
def test_strict_date(value):
    with pytest.raises(InvalidRequest):
        day(value)


@pytest.mark.parametrize('value', ['2024-99', '2024-2026', '2024/25', '-1', 'Season-1'])
def test_invalid_season(value):
    with pytest.raises(InvalidRequest):
        season(value)


@pytest.mark.parametrize('value', ['2024', '2024-2025', '2024-25', ' 2024-25 '])
def test_historical_seasons_normalize(value):
    assert season(value) == '2024-25'


@pytest.mark.parametrize('value', [-1, 0, 2**63, '9'*80, True, 1.5, '١', '-2', '1 OR 1=1'])
def test_invalid_id(value):
    with pytest.raises(InvalidRequest):
        integer(value)


@pytest.mark.parametrize('value', ['123', '١'*10, '../1234567', '002260000x'])
def test_invalid_game(value):
    with pytest.raises(InvalidRequest):
        game(value)


@pytest.mark.parametrize('payload', [
    'player_-1', 'player_1_extra', 'player_9223372036854775808',
    'pnav:-1:career::1:', 'pnav:1:evil::1:', 'pnav:1:seasons::0:',
    'pnav:1:season_detail:2024-99:1:', 'pnav:0:career::1:',
    'sb_nav:date:2026-02-30:', 'sb_nav:game:2026-01-01:abc',
    'boxscore:0022600001:evil:1:0:page', 'boxscore:0022600001:home:1:-1:page',
    'cmp:career:1:0:career', 'team:card:-1:East:1', 'team:conf::hacked:1',
    'arch:season:1990s:1995-99', 'arch_rtg:1995-96:evil:1:1990s',
])
async def test_bad_callbacks_stop_before_handler(payload):
    handler = AsyncMock()
    callback = create_mock_callback(payload)
    await InputValidationMiddleware()(handler, callback, {})
    handler.assert_not_called()
    callback.answer.assert_awaited_once()


def test_old_boxscore_and_service_zero_remain_valid():
    validate_raw_callback('boxscore:0022600001:home:1')
    validate_raw_callback('pnav:0:menu::1:')
    validate_raw_callback('cmp:start:1:0:career')
    validate_raw_callback('player_123')


@pytest.mark.parametrize('provider_class', [LocalStatsProvider, NBAApiAdapter])
@pytest.mark.parametrize('method,args', [
    ('get_player_bio', (-1,)), ('get_career_stats', (2**63,)),
    ('get_game_log', (-1,)), ('get_team_roster', (-1,)),
    ('get_standings', ('2024-99',)), ('get_scoreboard', ('2026-02-30',)),
    ('get_game_box_score', ('١'*10,)), ('get_season_detail', (1, '<b>')),
    ('get_season_detail', (1, None)), ('get_playoffs_summary', (None,)),
])
async def test_provider_rejects_before_io(provider_class, method, args):
    # Uninitialised provider makes any access to sessions/cache/transport fail the test.
    provider = object.__new__(provider_class)
    with pytest.raises(InvalidRequest):
        await getattr(provider, method)(*args)


async def test_refresh_rejects_unknown_operation_before_session():
    session = Mock(side_effect=AssertionError('No database access'))
    provider = LocalStatsProvider(session_factory=session)
    with pytest.raises(InvalidRequest):
        await provider.refresh('__import__', {})
    session.assert_not_called()


@pytest.mark.parametrize('payload', [
    'pnav:1.0:career::1:', 'pnav:1:career::1:troster_-1_East',
    'pnav:1:card::1:boxscore_0022600001_away_0',
    'glos:list::0:ai_season_9223372036854775808_2024-25',
])
async def test_forged_embedded_callback_fields_rejected(payload):
    handler = AsyncMock()
    await InputValidationMiddleware()(handler, create_mock_callback(payload), {})
    handler.assert_not_called()
