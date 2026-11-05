"""End-to-End (E2E) tests for historical honors: All-Defensive, All-Rookie, and EraGuard flows."""
import pytest

from bot.archive.handlers import (
    callback_archive_all_defensive,
    callback_archive_all_rookie,
    set_archive_stats_provider,
)
from bot.players.handlers import handle_player_nav_callback, set_stats_provider
from bot.archive.keyboards import (
    ArchiveDefensiveCallback,
    ArchiveNavCallback,
    ArchiveRookieCallback,
    get_archive_season_kb,
    get_season_card_kb,
)
from bot.players.keyboards import PlayerNavCallback
from tests.conftest import (
    MockStatsProvider,
    create_mock_callback,
)


@pytest.fixture(autouse=True)
def setup_mock_archive_providers():
    """Ensure mock stats providers are active for archive and player handlers during testing."""
    mock_provider = MockStatsProvider()
    set_archive_stats_provider(mock_provider)
    set_stats_provider(mock_provider)
    yield


@pytest.mark.asyncio
async def test_e2e_archive_all_defensive_jordan_and_return():
    """E2E Test: 1995-96 -> All-Defensive -> Click Michael Jordan -> Player Card -> Return to All-Defensive."""
    # 1. Open 1995-96 All-Defensive
    cb_data = ArchiveDefensiveCallback(season_id="1995-96", decade="1990s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_defensive(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "Сборные лучших защитников NBA" in sent_text
    assert "1995-96" in sent_text
    assert "Michael Jordan" in sent_text
    assert "Gary Payton" in sent_text
    assert "Scottie Pippen" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    jordan_btn = next((b for b in buttons if "Michael Jordan" in b.text), None)
    assert jordan_btn is not None
    assert "🥇" in jordan_btn.text

    jordan_cb_data = PlayerNavCallback.unpack(jordan_btn.callback_data)
    assert jordan_cb_data.action == "card"
    assert "alldef_1995_96" in jordan_cb_data.back_to

    # 2. Click Michael Jordan to open player profile
    cb_player = create_mock_callback(jordan_cb_data.pack())
    await handle_player_nav_callback(cb_player, jordan_cb_data)

    player_edit = cb_player.message.edit_text if cb_player.message.edit_text.called else cb_player.message.edit_caption
    player_text = player_edit.call_args.kwargs.get("text") or player_edit.call_args.kwargs.get("caption") or ""
    assert "Michael Jordan" in player_text or "Карточка" in player_text

    player_markup = player_edit.call_args.kwargs.get("reply_markup")
    assert player_markup is not None
    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "В защитные сборные" in b.text), None)
    assert return_btn is not None

    # 3. Click return button back to All-Defensive
    return_cb_data = ArchiveDefensiveCallback.unpack(return_btn.callback_data)
    assert return_cb_data.season_id == "1995-96"
    assert return_cb_data.decade == "1990s"

    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_archive_all_defensive(cb_return, return_cb_data)

    final_edit = cb_return.message.edit_text if cb_return.message.edit_text.called else cb_return.message.edit_caption
    final_text = final_edit.call_args.kwargs.get("text") or final_edit.call_args.kwargs.get("caption") or ""
    assert "Сборные лучших защитников NBA" in final_text
    assert "Dennis Rodman" in final_text


@pytest.mark.asyncio
async def test_e2e_archive_all_rookie_lebron_and_return():
    """E2E Test: 2003-04 -> All-Rookie -> Click LeBron James -> Player Card -> Return to All-Rookie."""
    # 1. Open 2003-04 All-Rookie
    cb_data = ArchiveRookieCallback(season_id="2003-04", decade="2000s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_rookie(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "1-я Сборная новичков NBA" in sent_text
    assert "2003-04" in sent_text
    assert "LeBron James" in sent_text
    assert "Carmelo Anthony" in sent_text
    assert "Dwyane Wade" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    lebron_btn = next((b for b in buttons if "LeBron James" in b.text), None)
    assert lebron_btn is not None
    assert "👶" in lebron_btn.text

    lebron_cb_data = PlayerNavCallback.unpack(lebron_btn.callback_data)
    assert lebron_cb_data.action == "card"
    assert "allrookie_2003_04" in lebron_cb_data.back_to

    # 2. Click LeBron James to open player profile
    cb_player = create_mock_callback(lebron_cb_data.pack())
    await handle_player_nav_callback(cb_player, lebron_cb_data)

    player_edit = cb_player.message.edit_text if cb_player.message.edit_text.called else cb_player.message.edit_caption
    player_text = player_edit.call_args.kwargs.get("text") or player_edit.call_args.kwargs.get("caption") or ""
    assert "LeBron James" in player_text or "Карточка" in player_text

    player_markup = player_edit.call_args.kwargs.get("reply_markup")
    assert player_markup is not None
    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "В сборную новичков" in b.text), None)
    assert return_btn is not None

    # 3. Click return button back to All-Rookie
    return_cb_data = ArchiveRookieCallback.unpack(return_btn.callback_data)
    assert return_cb_data.season_id == "2003-04"
    assert return_cb_data.decade == "2000s"

    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_archive_all_rookie(cb_return, return_cb_data)

    final_edit = cb_return.message.edit_text if cb_return.message.edit_text.called else cb_return.message.edit_caption
    final_text = final_edit.call_args.kwargs.get("text") or final_edit.call_args.kwargs.get("caption") or ""
    assert "1-я Сборная новичков NBA" in final_text
    assert "Chris Bosh" in final_text


def test_e2e_archive_season_1954_55_dynamic_eraguard_buttons():
    """Verify dynamic EraGuard button filtering in season card (1954-55 vs 1948-49 vs modern)."""
    # 1. 1954-55 (start_year=1954): All-NBA yes, All-Star yes, All-Defensive NO (<1968), All-Rookie NO (<1962)
    kb_54 = get_archive_season_kb("1954-55", "1950s & 40s")
    btn_texts_54 = [b.text for row in kb_54.inline_keyboard for b in row]
    assert any("All-NBA" in t for t in btn_texts_54)
    assert any("All-Star Game" in t for t in btn_texts_54)
    assert any("Таблица регулярки" in t for t in btn_texts_54)
    assert any("Сетка плей-офф" in t for t in btn_texts_54)
    assert not any("All-Defensive" in t for t in btn_texts_54)
    assert not any("All-Rookie" in t for t in btn_texts_54)

    # 2. 1948-49 (start_year=1948): All-NBA yes, All-Star NO (<1950), All-Defensive NO, All-Rookie NO
    kb_48 = get_archive_season_kb("1948-49", "1950s & 40s")
    btn_texts_48 = [b.text for row in kb_48.inline_keyboard for b in row]
    assert any("All-NBA" in t for t in btn_texts_48)
    assert not any("All-Star Game" in t for t in btn_texts_48)
    assert not any("All-Defensive" in t for t in btn_texts_48)
    assert not any("All-Rookie" in t for t in btn_texts_48)

    # 3. 1995-96: All buttons present
    kb_95 = get_archive_season_kb("1995-96", "1990s")
    btn_texts_95 = [b.text for row in kb_95.inline_keyboard for b in row]
    assert any("All-NBA" in t for t in btn_texts_95)
    assert any("All-Defensive" in t for t in btn_texts_95)
    assert any("All-Rookie" in t for t in btn_texts_95)
    assert any("All-Star Game" in t for t in btn_texts_95)


@pytest.mark.asyncio
async def test_e2e_archive_pre_era_notices_and_safe_rendering():
    """Verify direct navigation to pre-era All-Rookie and All-Defensive shows exact historical notices."""
    # Pre-era All-Rookie (1954-55)
    rook_cb = ArchiveRookieCallback(season_id="1954-55", decade="1950s & 40s")
    cb_rook = create_mock_callback(rook_cb.pack())
    await callback_archive_all_rookie(cb_rook, rook_cb)

    edit_mock = cb_rook.message.edit_text if cb_rook.message.edit_text.called else cb_rook.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "ℹ️ Сборная новичков NBA не вручалась до сезона 1962–63." in sent_text
    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    # No player buttons, only 2 navigation buttons
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    assert len(buttons) == 2
    assert any("В карточку сезона" in b.text for b in buttons)

    # Pre-era All-Defensive (1954-55)
    def_cb = ArchiveDefensiveCallback(season_id="1954-55", decade="1950s & 40s")
    cb_def = create_mock_callback(def_cb.pack())
    await callback_archive_all_defensive(cb_def, def_cb)

    edit_mock_def = cb_def.message.edit_text if cb_def.message.edit_text.called else cb_def.message.edit_caption
    sent_text_def = edit_mock_def.call_args.kwargs.get("text") or edit_mock_def.call_args.kwargs.get("caption") or ""
    assert "ℹ️ Сборные лучших защитников NBA не вручались до сезона 1968–69." in sent_text_def
    markup_def = edit_mock_def.call_args.kwargs.get("reply_markup")
    assert markup_def is not None
    buttons_def = [btn for row in markup_def.inline_keyboard for btn in row]
    assert len(buttons_def) == 2
    assert any("В карточку сезона" in b.text for b in buttons_def)
