"""End-to-End (E2E) tests for NBA Draft History Hub, Player Accolades, and 3-team All-Star flows (Sprint 7.2)."""
import pytest

from bot.handlers.archive import (
    callback_archive_all_star,
    callback_archive_draft,
    set_archive_stats_provider,
)
from bot.handlers.player import handle_player_nav_callback, set_stats_provider
from bot.keyboards.archive import (
    ArchiveDraftCallback,
    ArchiveNavCallback,
)
from bot.keyboards.player import PlayerNavCallback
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
async def test_e2e_season_2024_25_draft_button_opens_draft_view():
    """E2E Test 1: Season 2024-25 -> Click 'Драфт года' -> Opens Draft Table view."""
    cb_data = ArchiveDraftCallback(season_id="2024-25", round_num=1, page=1, decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_draft(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "🎓 <b>ДРАФТ NBA 2024 (Раунд 1)</b>" in sent_text
    assert "<pre>" in sent_text
    assert "│ 1  Z.Risacher   ATL" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    assert any("🔹 Раунд 1" in b.text for b in buttons)
    assert any("Раунд 2" in b.text for b in buttons)
    assert any("Стр. 1/" in b.text for b in buttons)
    assert any("Zaccharie Risacher" in b.text for b in buttons)


@pytest.mark.asyncio
async def test_e2e_draft_pagination_flow():
    """E2E Test 2: Draft view page 1 -> click 'След ▶️' -> moves to page 2."""
    cb_data = ArchiveDraftCallback(season_id="2024-25", round_num=1, page=2, decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_draft(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "🎓 <b>ДРАФТ NBA 2024 (Раунд 1)</b>" in sent_text
    assert "│ 12 N.Topić" in sent_text
    assert "│ 17 D.Knecht" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    assert any("Стр. 2/" in b.text for b in buttons)


@pytest.mark.asyncio
async def test_e2e_draft_round_toggle_flow():
    """E2E Test 3: Draft view Round 1 -> click 'Раунд 2' -> switches to Round 2 picks."""
    cb_data = ArchiveDraftCallback(season_id="2024-25", round_num=2, page=1, decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_draft(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "🎓 <b>ДРАФТ NBA 2024 (Раунд 2)</b>" in sent_text
    assert "│ 31 J.Mogbo      TOR" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    assert any("🔹 Раунд 2" in b.text for b in buttons)
    assert any("Раунд 1" in b.text and "🔹" not in b.text for b in buttons)


@pytest.mark.asyncio
async def test_e2e_draft_player_button_navigation():
    """E2E Test 4: Draft view -> click player profile button -> navigates to player card with back button."""
    cb_data = PlayerNavCallback(action="card", player_id=1642258, back_to="draft_2024_25_1_1")
    cb = create_mock_callback(cb_data.pack())

    await handle_player_nav_callback(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "👤 <b>" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    nav_btn = markup.inline_keyboard[-1][0]
    assert nav_btn.text == "⬅️ В драфт 2024-25"
    unpacked_cb = ArchiveDraftCallback.unpack(nav_btn.callback_data)
    assert unpacked_cb.season_id == "2024-25"
    assert unpacked_cb.round_num == 1
    assert unpacked_cb.page == 1


@pytest.mark.asyncio
async def test_e2e_player_card_back_to_draft_navigation():
    """E2E Test 5: Player card -> click '⬅️ В драфт 2024-25' -> successfully returns to draft view."""
    cb_data = ArchiveDraftCallback(season_id="2024-25", round_num=1, page=1, decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_draft(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "🎓 <b>ДРАФТ NBA 2024 (Раунд 1)</b>" in sent_text


@pytest.mark.asyncio
async def test_e2e_player_card_with_accolades_lebron():
    """E2E Test 6: Open player card for LeBron James (ID: 2544) -> displays full accolades showcase."""
    cb_data = PlayerNavCallback(action="card", player_id=2544, back_to="search")
    cb = create_mock_callback(cb_data.pack())

    await handle_player_nav_callback(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "LeBron James" in sent_text
    assert "🏆 <b>Подтверждённые карьерные достижения:</b>" in sent_text
    assert "4× Чемпион NBA" in sent_text
    assert "4× MVP лиги" in sent_text
    assert "21× All-NBA" in sent_text


@pytest.mark.asyncio
async def test_e2e_player_card_without_accolades_clean():
    """E2E Test 7: Open player card for player without accolades (ID: 888888) -> hides accolades block."""
    cb_data = PlayerNavCallback(action="card", player_id=888888, back_to="search")
    cb = create_mock_callback(cb_data.pack())

    await handle_player_nav_callback(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "Role Player" in sent_text
    assert "🏆 <b>Подтверждённые карьерные достижения:</b>" not in sent_text
    assert "Чемпион NBA" not in sent_text


@pytest.mark.asyncio
async def test_e2e_asg_2024_25_all_3_teams_and_bracket():
    """E2E Test 8: Season 2024-25 -> ASG view -> shows all 3 teams, bracket, contest winners, and player buttons."""
    cb_data = ArchiveNavCallback(action="all_star", season_id="2024-25", decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_star(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "All-Star Game 2024-25" in sent_text
    assert "Team Shaq" in sent_text
    assert "Team Chuck" in sent_text
    assert "Team Kenny" in sent_text
    assert "Stephen Curry" in sent_text
    assert "Сетка турнира:" in sent_text
    assert "Mac McClung" not in sent_text  # No accepted contest source.

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("Stephen Curry" in b for b in buttons)
    assert any("Anthony Edwards" in b or "Nikola Jokic" in b for b in buttons)
    assert any("Donovan Mitchell" in b for b in buttons)


@pytest.mark.asyncio
async def test_e2e_asg_2025_26_all_3_teams_and_bracket():
    """E2E Test 9: Season 2025-26 -> ASG view -> shows Team Stars, Team Stripes, Team World with round-robin bracket."""
    cb_data = ArchiveNavCallback(action="all_star", season_id="2025-26", decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_star(cb, cb_data)
    assert cb.answer.called

    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "All-Star Game 2025-26" in sent_text
    assert "Team Stars" in sent_text
    assert "Team Stripes" in sent_text
    assert "Team World" in sent_text
    assert "Anthony Edwards" in sent_text
    assert "Сетка турнира:" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("Anthony Edwards" in b for b in buttons)
    assert any("Luka Doncic" in b or "Giannis Antetokounmpo" in b for b in buttons)


@pytest.mark.asyncio
async def test_e2e_season_2026_27_draft_is_available():
    """The 2026 draft happened before the 2026-27 regular season."""
    data = ArchiveDraftCallback(season_id='2026-27', round_num=1, page=1, decade='2020s')
    callback = create_mock_callback(data.pack())
    await callback_archive_draft(callback, data)
    assert callback.answer.called
    edit = callback.message.edit_text if callback.message.edit_text.called else callback.message.edit_caption
    text = edit.call_args.kwargs.get('text') or edit.call_args.kwargs.get('caption')
    assert 'ДРАФТ NBA 2026' in text
    assert '<pre>' in text
