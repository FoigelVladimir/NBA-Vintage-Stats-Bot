"""End-to-End (E2E) test for the Player Rating OVR per-season flow and navigation stack preservation."""
import pytest
from aiogram.types import InlineKeyboardMarkup

from bot.handlers import player as player_module
from bot.keyboards import PlayerNavCallback
from bot.schemas.stats import PlayerSeasonSummaryDTO
from tests.conftest import (
    MockStatsProvider,
    create_mock_callback,
    create_mock_message,
)


@pytest.fixture(autouse=True)
def inject_mock_stats_provider(monkeypatch):
    """Inject predictable MockStatsProvider into player handler for E2E tests."""
    original_provider = player_module.stats_provider
    mock_prov = MockStatsProvider()
    player_module.stats_provider = mock_prov
    from bot.loader import ai_analytics_service
    from tests.fixtures.rating_view import install_rating_view
    install_rating_view(monkeypatch, ai_analytics_service, mock_prov)
    yield mock_prov
    player_module.stats_provider = original_provider


@pytest.mark.asyncio
async def test_e2e_player_rating_flow_and_navigation():
    """E2E Test: Player card has no separate OVR button -> click '🧠 AI Аналитика' -> AI Lab season grid -> select season -> AI Lab card -> change season -> back to card."""
    # 1. Primary card rendering with back_to context
    msg = create_mock_message("placeholder")
    await player_module.send_player_card(msg, player_id=2544, is_edit=False, back_to="search")

    msg.answer.assert_called_once()
    initial_kb: InlineKeyboardMarkup = msg.answer.call_args.kwargs["reply_markup"]

    # Verify [ ⭐ Рейтинг OVR ] button is ABSENT
    rating_btn = None
    ai_btn = None
    for row in initial_kb.inline_keyboard:
        for btn in row:
            if "Рейтинг OVR" in btn.text:
                rating_btn = btn
            elif "AI Аналитика" in btn.text:
                ai_btn = btn

    assert rating_btn is None, "Button [ ⭐ Рейтинг OVR ] must NOT be present on player card keyboard"
    assert ai_btn is None, "AI is not exposed in the first release"
    # Previously sent AI callbacks remain navigable with an explicit view fixture.
    from aiogram.types import InlineKeyboardButton
    ai_btn = InlineKeyboardButton(text='Legacy AI', callback_data=PlayerNavCallback(
        player_id=2544, action='ai_insight', back_to='search').pack())
    ai_cb = PlayerNavCallback.unpack(ai_btn.callback_data)
    assert ai_cb.action == "ai_insight"
    assert ai_cb.player_id == 2544
    assert ai_cb.back_to == "search"

    # 2. Click [ 🧠 AI Аналитика ] -> opens Season Selection Grid
    chat_msg = create_mock_message("placeholder")
    callback = create_mock_callback(ai_btn.callback_data, message=chat_msg)
    await player_module.handle_player_nav_callback(callback, ai_cb)

    chat_msg.edit_text.assert_called_once()
    seasons_text = chat_msg.edit_text.call_args.kwargs["text"]
    seasons_kb: InlineKeyboardMarkup = chat_msg.edit_text.call_args.kwargs["reply_markup"]

    assert "AI LAB: ВЫБОР СЕЗОНА" in seasons_text
    assert "LeBron James" in seasons_text

    # Verify season buttons in grid
    season_buttons = [btn for row in seasons_kb.inline_keyboard for btn in row if "20" in btn.text or "19" in btn.text]
    assert len(season_buttons) >= 1, "Must contain season buttons in grid"

    target_season_btn = next((b for b in season_buttons if "2024-25" in b.text), season_buttons[0])
    target_cb = PlayerNavCallback.unpack(target_season_btn.callback_data)
    assert target_cb.action == "ai_season_select"
    assert target_cb.season in ("2024-25", target_season_btn.text)
    assert target_cb.back_to == "search"

    # 3. Click season button -> opens AI Lab profile screen for selected season
    profile_msg = create_mock_message("placeholder")
    profile_callback = create_mock_callback(target_season_btn.callback_data, message=profile_msg)
    await player_module.handle_player_nav_callback(profile_callback, target_cb)

    profile_msg.edit_text.assert_called_once()
    rating_text = profile_msg.edit_text.call_args.kwargs["text"]
    rating_kb: InlineKeyboardMarkup = profile_msg.edit_text.call_args.kwargs["reply_markup"]

    # Verify AI Lab header, monospace <pre> block, and core metrics
    assert "AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ" in rating_text
    assert "<pre>" in rating_text and "</pre>" in rating_text
    assert "⭐ OVR:" in rating_text
    assert "SCO " in rating_text
    assert "PLM " in rating_text
    assert "DEF " in rating_text
    assert "REB " in rating_text
    assert "IMP " in rating_text
    assert "AI Scouting Report:" in rating_text

    # Strict monospace line width <= 30 chars
    pre_content = rating_text.split("<pre>\n")[1].split("\n</pre>")[0]
    for line in pre_content.splitlines():
        assert len(line) <= 30, f"Line '{line}' exceeds 30 chars"

    # Verify no textual plus/minus blocks
    assert "плюсы" not in rating_text.lower()
    assert "минусы" not in rating_text.lower()

    # 4. Under profile: find [ 🗓 Сменить сезон ], [ ⬅️ В карточку игрока ], [ 🏠 Главное меню ]
    change_season_btn = None
    back_to_card_btn = None
    home_btn = None
    for row in rating_kb.inline_keyboard:
        for btn in row:
            if "Сменить сезон" in btn.text:
                change_season_btn = btn
            elif "В карточку игрока" in btn.text:
                back_to_card_btn = btn
            elif "Главное меню" in btn.text:
                home_btn = btn

    assert change_season_btn is not None, "Button [ 🗓 Сменить сезон ] must be present"
    assert back_to_card_btn is not None, "Button [ ⬅️ В карточку игрока ] must be present"
    assert home_btn is not None, "Button [ 🏠 Главное меню ] must be present"

    # 5. Click [ 🗓 Сменить сезон ] -> returns to season selection grid preserving back_to context
    cs_cb = PlayerNavCallback.unpack(change_season_btn.callback_data)
    assert cs_cb.action in ("ai_seasons", "ai_insight")
    assert cs_cb.back_to == "search"

    cs_msg = create_mock_message("placeholder")
    cs_callback = create_mock_callback(change_season_btn.callback_data, message=cs_msg)
    await player_module.handle_player_nav_callback(cs_callback, cs_cb)

    cs_msg.edit_text.assert_called_once()
    assert "AI LAB: ВЫБОР СЕЗОНА" in cs_msg.edit_text.call_args.kwargs["text"]
    cs_kb: InlineKeyboardMarkup = cs_msg.edit_text.call_args.kwargs["reply_markup"]

    # 6. From seasons grid, click [ ⬅️ В карточку игрока ]
    grid_back_btn = None
    for row in cs_kb.inline_keyboard:
        for btn in row:
            if "В карточку игрока" in btn.text:
                grid_back_btn = btn

    assert grid_back_btn is not None
    grid_back_cb = PlayerNavCallback.unpack(grid_back_btn.callback_data)
    assert grid_back_cb.action == "card"
    assert grid_back_cb.back_to == "search"

    card_msg = create_mock_message("placeholder")
    back_query = create_mock_callback(grid_back_btn.callback_data, message=card_msg)
    await player_module.handle_player_nav_callback(back_query, grid_back_cb)

    card_msg.edit_text.assert_called_once()
    restored_text = card_msg.edit_text.call_args.kwargs["text"]
    assert "LeBron James" in restored_text


@pytest.mark.asyncio
async def test_e2e_ai_seasons_pagination_and_selection(monkeypatch):
    """E2E Test: Seasons grid pagination (>8 seasons) and selecting season on page 2."""
    many_seasons = [
        PlayerSeasonSummaryDTO(
            season_id=f"{2024 - i}-{str(2025 - i)[2:]}",
            team_abbreviation="NBA",
            gp=70,
            pts_per_game=25.0,
            reb_per_game=7.0,
            ast_per_game=7.0,
        )
        for i in range(18)
    ]

    class ManySeasonsMockProvider(MockStatsProvider):
        async def get_seasons_list(self, player_id: int):
            return many_seasons

    custom_provider = ManySeasonsMockProvider()
    monkeypatch.setattr(player_module, "stats_provider", custom_provider)

    # 1. Open AI Lab season selector
    cb_data = PlayerNavCallback(player_id=2544, action="ai_insight", page=1, back_to="roster")
    msg = create_mock_message("placeholder")
    callback = create_mock_callback(cb_data.pack(), message=msg)
    await player_module.handle_player_nav_callback(callback, cb_data)

    msg.edit_text.assert_called_once()
    kb_p1: InlineKeyboardMarkup = msg.edit_text.call_args.kwargs["reply_markup"]

    buttons_p1 = [b for row in kb_p1.inline_keyboard for b in row]
    assert any("Стр. 1/3" in b.text for b in buttons_p1)
    next_btn = next((b for b in buttons_p1 if "▶️" in b.text), None)
    assert next_btn is not None

    # 2. Click next page
    next_cb = PlayerNavCallback.unpack(next_btn.callback_data)
    assert next_cb.page == 2
    assert next_cb.back_to == "roster"

    msg_p2 = create_mock_message("placeholder")
    cb_p2 = create_mock_callback(next_btn.callback_data, message=msg_p2)
    await player_module.handle_player_nav_callback(cb_p2, next_cb)

    msg_p2.edit_text.assert_called_once()
    kb_p2: InlineKeyboardMarkup = msg_p2.edit_text.call_args.kwargs["reply_markup"]
    buttons_p2 = [b for row in kb_p2.inline_keyboard for b in row]

    assert any("Стр. 2/3" in b.text for b in buttons_p2)
    assert any("◀️" in b.text for b in buttons_p2)
    assert any("▶️" in b.text for b in buttons_p2)

    # 3. Select a season from Page 2
    season_btn_p2 = next((b for b in buttons_p2 if "201" in b.text or "202" in b.text), None)
    assert season_btn_p2 is not None

    season_cb = PlayerNavCallback.unpack(season_btn_p2.callback_data)
    assert season_cb.action == "ai_season_select"
    assert season_cb.back_to == "roster"

    msg_detail = create_mock_message("placeholder")
    cb_detail = create_mock_callback(season_btn_p2.callback_data, message=msg_detail)
    await player_module.handle_player_nav_callback(cb_detail, season_cb)

    msg_detail.edit_text.assert_called_once()
    detail_text = msg_detail.edit_text.call_args.kwargs["text"]
    assert "AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ" in detail_text
    assert "<pre>" in detail_text and "</pre>" in detail_text

    pre_lines = detail_text.split("<pre>\n")[1].split("\n</pre>")[0].splitlines()
    for l in pre_lines:
        assert len(l) <= 30, f"Line length {len(l)} > 30: {l}"
