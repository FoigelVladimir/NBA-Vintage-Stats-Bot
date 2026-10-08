"""E2E Test: Full round-trip navigation from Player Card through AI Analytics to Glossary Hub and back."""
import pytest
from unittest.mock import AsyncMock

from bot.handlers.glossary import (
    handle_glossary_callback,
    handle_glossary_raw_callback,
)
from bot.handlers.player import handle_player_nav_callback, set_stats_provider
from bot.keyboards.glossary import GlossaryNavCallback
from bot.keyboards.player import (
    PlayerNavCallback,
    get_player_card_kb,
)
from bot.presentation.grid_formatter import RATING_METRICS_TOOLTIPS
from bot.services.cache_service import CacheService
from bot.services.percentile_rating_service import PercentileRatingService
from bot.services.stub_ai_analytics_service import StubAIAnalyticsService
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture
def setup_services(monkeypatch):
    """Setup in-memory mock provider and stub AI analytics service."""
    provider = MockStatsProvider()
    set_stats_provider(provider)

    cache = CacheService()
    rating_svc = PercentileRatingService(cache_service=cache, stats_provider=provider)
    ai_svc = StubAIAnalyticsService(
        stats_provider=provider,
        rating_service=rating_svc,
        cache_service=cache,
    )

    from tests.fixtures.rating_view import install_rating_view
    install_rating_view(monkeypatch, ai_svc, provider)
    import bot.loader
    original_ai_service = getattr(bot.loader, "ai_analytics_service", None)
    bot.loader.ai_analytics_service = ai_svc

    yield provider, ai_svc

    if original_ai_service is not None:
        bot.loader.ai_analytics_service = original_ai_service


@pytest.mark.asyncio
async def test_e2e_ai_analytics_glossary_roundtrip_flow(setup_services):
    """Verify complete end-to-end roundtrip:
    1. Player Card -> click [ 🧠 AI Аналитика ]
    2. AI Seasons selector -> choose season '2015-16'
    3. AI Lab profile screen displayed with RATING_METRICS_TOOLTIPS and monospace bar charts
    4. Click [ 💡 Справка по статам ] -> open Glossary Hub with [ ⬅️ В AI-аналитику ] button
    5. Navigate into metric detail [ 📌 GmSc ] -> verify [ ⬅️ В AI-аналитику ] persists
    6. Click [ ⬅️ В AI-аналитику ] -> return to AI Lab screen for the exact same season without loss of state.
    """
    player_id = 201939  # Stephen Curry
    season_target = "2015-16"

    # --- STEP 1: Player Card keyboard check ---
    card_kb = get_player_card_kb(player_id=player_id, is_active=True, season="2024-25")
    ai_btn = next(
        (b for row in card_kb.inline_keyboard for b in row if "AI Аналитика" in b.text),
        None,
    )
    assert ai_btn is None, "AI is hidden in the first release"
    from aiogram.types import InlineKeyboardButton
    cb_ai_card = PlayerNavCallback(player_id=player_id, action='ai_insight')
    ai_btn = InlineKeyboardButton(text='Legacy AI', callback_data=cb_ai_card.pack())

    # --- STEP 2: Trigger AI Seasons selection screen ---
    cb_msg = create_mock_message("dummy")
    cb_step2 = create_mock_callback(ai_btn.callback_data, message=cb_msg)
    await handle_player_nav_callback(cb_step2, cb_ai_card)

    assert cb_step2.answer.called
    assert cb_msg.edit_text.called or cb_msg.edit_caption.called
    seasons_screen_text = (
        cb_msg.edit_text.call_args[0][0]
        if cb_msg.edit_text.call_args[0]
        else cb_msg.edit_text.call_args.kwargs.get("text", "")
    )
    assert "AI LAB: ВЫБОР СЕЗОНА" in seasons_screen_text
    seasons_kb = (
        cb_msg.edit_text.call_args[0][1]
        if len(cb_msg.edit_text.call_args[0]) > 1
        else cb_msg.edit_text.call_args.kwargs.get("reply_markup")
    )
    assert seasons_kb is not None

    # --- STEP 3: Select Season '2015-16' in AI Lab ---
    season_btn_cb = PlayerNavCallback(
        action="ai_season_select",
        player_id=player_id,
        season=season_target,
    )
    cb_step3 = create_mock_callback(season_btn_cb.pack(), message=cb_msg)
    await handle_player_nav_callback(cb_step3, season_btn_cb)

    assert cb_step3.answer.called
    ai_screen_text = (
        cb_msg.edit_text.call_args[0][0]
        if cb_msg.edit_text.call_args[0]
        else cb_msg.edit_text.call_args.kwargs.get("text", "")
    )

    # Validate AI Screen layout and Tooltips block
    assert "🧠 <b>AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ</b>" in ai_screen_text
    assert f"Игрок: <b>Stephen Curry</b> (Сезон {season_target})" in ai_screen_text
    assert "<pre>" in ai_screen_text and "</pre>" in ai_screen_text
    assert RATING_METRICS_TOOLTIPS in ai_screen_text
    assert "📖 <b>Компоненты рейтинга:</b>" in ai_screen_text
    assert "• <b>SCO (Скоринг):</b> Набор очков (PTS) и эффективность бросков (TS% / FG%)" in ai_screen_text
    assert "• <b>PLM (Плеймейкинг):</b> Передачи (AST), чистота контроля мяча (AST/TOV)" in ai_screen_text
    assert "• <b>DEF (Защита):</b> Перехваты и блоки (Stocks), персональные фолы (PF)" in ai_screen_text
    assert "• <b>REB (Подборы):</b> Работа на щитах в атаке (OREB) и защите (DREB)" in ai_screen_text
    assert "• <b>IMP (Импакт):</b> Продуктивность матча Hollinger GmSc и влияние на результат" in ai_screen_text
    assert "🤖 <b>AI Scouting Report:</b>" in ai_screen_text

    # Verify monospace constraint: all lines inside <pre> <= 30 chars
    pre_start = ai_screen_text.find("<pre>") + len("<pre>")
    pre_end = ai_screen_text.find("</pre>")
    for line in ai_screen_text[pre_start:pre_end].strip().split("\n"):
        assert len(line) <= 30, f"Monospace line '{line}' exceeds 30 chars"

    # Verify Keyboard on AI screen
    ai_kb = (
        cb_msg.edit_text.call_args[0][1]
        if len(cb_msg.edit_text.call_args[0]) > 1
        else cb_msg.edit_text.call_args.kwargs.get("reply_markup")
    )
    assert ai_kb is not None
    assert len(ai_kb.inline_keyboard) == 3

    # Row 1: Change season
    assert "🗓 Сменить сезон" in ai_kb.inline_keyboard[0][0].text

    # Row 2: Glossary Hub link
    spravka_btn = ai_kb.inline_keyboard[1][0]
    assert "💡 Справка по статам" in spravka_btn.text
    expected_glossary_cb = f"glossary:hub:ai_season_{player_id}_{season_target}"
    assert spravka_btn.callback_data == expected_glossary_cb

    # Row 3: Back to card & Menu
    assert "⬅️ В карточку игрока" in ai_kb.inline_keyboard[2][0].text
    assert "🏠 Главное меню" in ai_kb.inline_keyboard[2][1].text

    # --- STEP 4: Click [ 💡 Справка по статам ] -> open Glossary Hub ---
    cb_step4 = create_mock_callback(expected_glossary_cb, message=cb_msg)
    await handle_glossary_raw_callback(cb_step4)

    assert cb_step4.answer.called
    glossary_text = (
        cb_msg.edit_text.call_args[0][0]
        if cb_msg.edit_text.call_args[0]
        else cb_msg.edit_text.call_args.kwargs.get("text", "")
    )
    assert "💡 <b>Справка по статам: Разбор баскетбольных терминов и метрик</b>" in glossary_text

    glossary_kb = (
        cb_msg.edit_text.call_args[0][1]
        if len(cb_msg.edit_text.call_args[0]) > 1
        else cb_msg.edit_text.call_args.kwargs.get("reply_markup")
    )
    assert glossary_kb is not None

    # Contextual return button back to AI Analytics
    glossary_back_btn = next(
        (b for row in glossary_kb.inline_keyboard for b in row if "В AI-аналитику" in b.text),
        None,
    )
    assert glossary_back_btn is not None, "Button [ ⬅️ В AI-аналитику ] must be present in Glossary Hub"

    back_pnav = PlayerNavCallback.unpack(glossary_back_btn.callback_data)
    assert back_pnav.action == "ai_season_select"
    assert back_pnav.player_id == player_id
    assert back_pnav.season == season_target

    # --- STEP 5: Drill down into a specific metric [ 📌 GmSc ] ---
    cb_detail_data = GlossaryNavCallback(
        action="detail",
        code="GmSc",
        back_player_id=player_id,
        back_to=f"ai_season_{player_id}_{season_target}",
    )
    cb_step5 = create_mock_callback(cb_detail_data.pack(), message=cb_msg)
    await handle_glossary_callback(cb_step5, cb_detail_data)

    assert cb_step5.answer.called
    detail_text = (
        cb_msg.edit_text.call_args[0][0]
        if cb_msg.edit_text.call_args[0]
        else cb_msg.edit_text.call_args.kwargs.get("text", "")
    )
    assert "Game Score" in detail_text

    detail_kb = (
        cb_msg.edit_text.call_args[0][1]
        if len(cb_msg.edit_text.call_args[0]) > 1
        else cb_msg.edit_text.call_args.kwargs.get("reply_markup")
    )
    detail_back_btn = next(
        (b for row in detail_kb.inline_keyboard for b in row if "В AI-аналитику" in b.text),
        None,
    )
    assert detail_back_btn is not None, "Button [ ⬅️ В AI-аналитику ] must be present on metric detail view"

    # --- STEP 6: Click [ ⬅️ В AI-аналитику ] -> return to AI Analytics screen ---
    cb_step6 = create_mock_callback(detail_back_btn.callback_data, message=cb_msg)
    await handle_player_nav_callback(cb_step6, back_pnav)

    assert cb_step6.answer.called
    returned_text = (
        cb_msg.edit_text.call_args[0][0]
        if cb_msg.edit_text.call_args[0]
        else cb_msg.edit_text.call_args.kwargs.get("text", "")
    )

    # Returned screen should match target season and retain tooltips and full structure
    assert "🧠 <b>AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ</b>" in returned_text
    assert f"Игрок: <b>Stephen Curry</b> (Сезон {season_target})" in returned_text
    assert RATING_METRICS_TOOLTIPS in returned_text
    assert "🤖 <b>AI Scouting Report:</b>" in returned_text

    returned_kb = (
        cb_msg.edit_text.call_args[0][1]
        if len(cb_msg.edit_text.call_args[0]) > 1
        else cb_msg.edit_text.call_args.kwargs.get("reply_markup")
    )
    assert len(returned_kb.inline_keyboard) == 3
    assert "💡 Справка по статам" in returned_kb.inline_keyboard[1][0].text
