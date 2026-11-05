import pytest
from bot.comparison.navigation_context import pack_context, unpack_context
from bot.comparison.keyboards import get_compare_screen_kb
from bot.glossary.keyboards import GlossaryNavCallback, get_glossary_overview_kb, get_metric_detail_kb


@pytest.mark.parametrize('mode,s1,s2', [('career',None,None),('season','2015-16','2025-26')])
def test_comparison_context_roundtrip_and_telegram_limit(mode,s1,s2):
    context=pack_context(2544,1629029,mode,s1,s2)
    assert unpack_context(context)==dict(p1_id=2544,p2_id=1629029,compare_mode=mode,season1=s1,season2=s2)
    screen=get_compare_screen_kb(2544,1629029,mode,s1,s2)
    help_button=next(b for row in screen.inline_keyboard for b in row if 'метрики' in b.text)
    assert GlossaryNavCallback.unpack(help_button.callback_data).back_to==context
    for keyboard in (screen,get_glossary_overview_kb(back_to=context),get_metric_detail_kb('ORTG_DRTG',back_to=context)):
        callbacks=[b.callback_data for row in keyboard.inline_keyboard for b in row]
        assert all(len(c.encode('utf-8'))<=64 for c in callbacks if c)
    assert any(b.callback_data=='cmpback:'+context for row in get_glossary_overview_kb(back_to=context).inline_keyboard for b in row)


def test_invalid_comparison_context_is_rejected():
    with pytest.raises(ValueError):
        unpack_context('c.1.1.c.0.0')


@pytest.mark.asyncio
async def test_glossary_return_keeps_players_and_seasons(monkeypatch):
    from unittest.mock import AsyncMock
    from bot.glossary.handlers import handle_compare_glossary_return
    from tests.conftest import create_mock_callback
    from tests.conftest import MockStatsProvider
    from bot.services.handler_services import HandlerServices
    from bot.services.official_analytics_service import OfficialAnalyticsService
    from bot.players.search import PlayerSearchService
    provider = MockStatsProvider()
    services = HandlerServices(provider, OfficialAnalyticsService(provider), PlayerSearchService())
    render=AsyncMock()
    monkeypatch.setattr('bot.comparison.handlers.render_and_send_comparison',render)
    callback=create_mock_callback('cmpback:'+pack_context(2544,1629029,'season','2015-16','2025-26'))
    await handle_compare_glossary_return(callback, services=services)
    render.assert_awaited_once_with(callback.message,p1_id=2544,p2_id=1629029,
        compare_mode='season',season1='2015-16',season2='2025-26',is_edit=True,services=services)
