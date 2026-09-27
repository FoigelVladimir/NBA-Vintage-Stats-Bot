"""End-to-End (E2E) tests for the Historical Archive Hub, All-NBA teams, and ML Feature Store."""
import pytest
from unittest.mock import AsyncMock

from bot.database.models import SeasonArchive
from bot.database.repositories.archive import ArchiveRepository
from bot.handlers.archive import (
    callback_all_nba,
    callback_all_star,
    callback_archive_decade,
    callback_archive_global_menu,
    callback_archive_menu,
    callback_archive_season,
    cmd_archive_menu,
    set_archive_stats_provider,
)
from bot.handlers.player import handle_player_nav_callback, set_stats_provider
from bot.keyboards.archive import ArchiveNavCallback
from bot.keyboards.player import PlayerNavCallback
from bot.schemas.ml_features import (
    AIAnalyticsPayloadDTO,
    OfficialMetricsDTO,
    PlayerFeatureVectorDTO,
)
from bot.services.official_analytics_service import OfficialAnalyticsService
from bot.services.stub_ai_analytics_service import StubAIAnalyticsService
from tests.conftest import (
    MockStatsProvider,
    SAMPLE_SEASONS_DATA,
    create_mock_callback,
    create_mock_message,
)


@pytest.fixture(autouse=True)
def setup_mock_archive_providers():
    """Ensure mock stats providers are active for archive and player handlers during testing."""
    mock_provider = MockStatsProvider()
    set_archive_stats_provider(mock_provider)
    set_stats_provider(mock_provider)
    yield


@pytest.mark.asyncio
async def test_e2e_archive_menu_command_and_callback():
    """E2E Test: User opens Archive Hub via /archive command or inline menu callback."""
    # Test 1: Command /archive
    msg = create_mock_message("/archive")
    await cmd_archive_menu(msg)

    assert msg.answer.called
    call_text = msg.answer.call_args[0][0] if msg.answer.call_args[0] else msg.answer.call_args.kwargs.get("text", "")
    assert "Архив" in call_text

    markup = msg.answer.call_args.kwargs.get("reply_markup")
    assert markup is not None
    # 8 decades + 1 main menu button
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    assert len(buttons) >= 9

    # Test 2: Inline callback action="menu"
    cb = create_mock_callback(ArchiveNavCallback(action="menu").pack())
    await callback_archive_menu(cb)
    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    assert edit_mock.called


@pytest.mark.asyncio
async def test_e2e_archive_decade_seasons_grid(test_session_maker):
    """E2E Test: User clicks '1990-е' decade and views grid of 1990s seasons."""
    async with test_session_maker() as session:
        repo = ArchiveRepository(session)
        await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

        cb_data = ArchiveNavCallback(action="decade", decade="1990s")
        cb = create_mock_callback(cb_data.pack())

        await callback_archive_decade(cb, cb_data, repo)

        assert cb.answer.called
        edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        assert edit_mock.called

        sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
        assert "1990" in sent_text

        markup = edit_mock.call_args.kwargs.get("reply_markup")
        assert markup is not None
        button_texts = [btn.text for row in markup.inline_keyboard for btn in row]
        assert any("1995-96" in t for t in button_texts)
        assert any("1996-97" in t for t in button_texts)
        assert any("К эпохам" in t for t in button_texts)


@pytest.mark.asyncio
async def test_e2e_archive_season_card(test_session_maker):
    """E2E Test: User clicks on season '1995-96' and views historical championship card."""
    async with test_session_maker() as session:
        repo = ArchiveRepository(session)
        await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

        cb_data = ArchiveNavCallback(action="season", season_id="1995-96", decade="1990s")
        cb = create_mock_callback(cb_data.pack())

        await callback_archive_season(cb, cb_data, repo)

        assert cb.answer.called
        edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        assert edit_mock.called

        sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
        assert "1995-96" in sent_text
        assert "Chicago Bulls" in sent_text
        assert "Seattle SuperSonics" in sent_text
        assert "4-2" in sent_text
        assert "Michael Jordan" in sent_text

        markup = edit_mock.call_args.kwargs.get("reply_markup")
        assert markup is not None
        btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
        assert any("All-NBA" in t for t in btn_texts)
        assert any("All-Star Game" in t for t in btn_texts)
        assert any("К списку сезонов" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_archive_all_nba_screen_and_cross_link():
    """E2E Test: User views All-NBA teams for 1995-96, clicks Michael Jordan, and returns back seamlessly."""
    # Step 1: Open All-NBA screen
    arch_cb_data = ArchiveNavCallback(action="all_nba", season_id="1995-96", decade="1990s")
    cb_all_nba = create_mock_callback(arch_cb_data.pack())

    await callback_all_nba(cb_all_nba, arch_cb_data)

    assert cb_all_nba.answer.called
    edit_mock = cb_all_nba.message.edit_text if cb_all_nba.message.edit_text.called else cb_all_nba.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "All-NBA" in sent_text
    assert "1995-96" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]
    mj_btn = next((b for b in buttons if "Michael Jordan" in b.text), None)
    assert mj_btn is not None

    # Step 2: Click Michael Jordan button to navigate to player card with back_to
    pnav_cb_data = PlayerNavCallback.unpack(mj_btn.callback_data)
    assert pnav_cb_data.player_id == 893
    assert pnav_cb_data.action == "card"
    assert "allnba_1995_96_1990s" in pnav_cb_data.back_to

    cb_player = create_mock_callback(mj_btn.callback_data)
    await handle_player_nav_callback(cb_player, pnav_cb_data)

    assert cb_player.answer.called
    player_card_mock = cb_player.message.edit_caption if cb_player.message.edit_caption.called else cb_player.message.edit_text
    player_markup = player_card_mock.call_args.kwargs.get("reply_markup")
    assert player_markup is not None

    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "В сборные All-NBA" in b.text), None)
    assert return_btn is not None

    # Step 3: Click return button and verify it routes back to All-NBA callback
    return_cb_data = ArchiveNavCallback.unpack(return_btn.callback_data)
    assert return_cb_data.action == "all_nba"
    assert return_cb_data.season_id == "1995-96"
    assert return_cb_data.decade == "1990s"

    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_all_nba(cb_return, return_cb_data)
    assert cb_return.answer.called


@pytest.mark.asyncio
async def test_e2e_archive_all_star_game():
    """E2E Test: User clicks 'All-Star Game' and views summary of the 1995-96 All-Star match."""
    arch_cb_data = ArchiveNavCallback(action="all_star", season_id="1995-96", decade="1990s")
    cb_all_star = create_mock_callback(arch_cb_data.pack())

    await callback_all_star(cb_all_star, arch_cb_data)

    assert cb_all_star.answer.called
    edit_mock = cb_all_star.message.edit_text if cb_all_star.message.edit_text.called else cb_all_star.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "Матч Всех Звезд" in sent_text
    assert "1995-96" in sent_text
    assert "129 : 118" in sent_text
    assert "Michael Jordan" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("карточку сезона" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_archive_global_menu_button():
    """E2E Test: User clicks 'Главное меню' from Archive Hub and receives main keyboard."""
    cb = create_mock_callback(ArchiveNavCallback(action="global_menu").pack())
    await callback_archive_global_menu(cb)

    assert cb.answer.called
    assert cb.message.answer.called
    reply_markup = cb.message.answer.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None


@pytest.mark.asyncio
async def test_e2e_official_analytics_and_stub_ai_pipeline():
    """E2E Test: Feature Store pipeline extracts official NBA metrics and stub AI returns pending status."""
    mock_provider = MockStatsProvider()
    official_service = OfficialAnalyticsService(stats_provider=mock_provider)
    ai_service = StubAIAnalyticsService(stats_provider=mock_provider, official_service=official_service)

    # 1. Official Feature extraction
    feature_vector = await official_service.assemble_feature_vector(player_id=2544, season="2024-25")
    assert isinstance(feature_vector, PlayerFeatureVectorDTO)
    assert feature_vector.player_id == 2544
    assert feature_vector.season == "2024-25"
    assert feature_vector.metrics.game_score > 0.0
    assert feature_vector.metrics.true_shooting_pct > 0.0
    assert feature_vector.metrics.stocks_per_game > 0.0

    # 2. Stub AI Analytics extension point
    ai_payload = await ai_service.get_ai_insight(player_id=2544, season="2024-25")
    assert isinstance(ai_payload, AIAnalyticsPayloadDTO)
    assert ai_payload.is_ai_available is False
    assert ai_payload.ai_power_rating is None
    assert "НЕЙРОСЕТЕВОЙ АНАЛИТИКИ (AI LAB)" in ai_payload.ai_tactical_summary
