"""End-to-End (E2E) tests for the Historical Archive Hub, All-NBA teams, and ML Feature Store."""
import pytest
from unittest.mock import AsyncMock
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from bot.database.models import SeasonArchive
from bot.database.repositories.archive import ArchiveRepository
from bot.database.repositories.season_roster import SeasonRosterRepository
from bot.schemas.team import TeamSeasonAppearanceDTO
from bot.handlers.archive import (
    callback_all_nba,
    callback_all_star,
    callback_archive_decade,
    callback_archive_global_menu,
    callback_archive_menu,
    callback_archive_playoffs_view,
    callback_archive_roster_view,
    callback_archive_season,
    callback_archive_standings_view,
    cmd_archive_menu,
    set_archive_stats_provider,
)
from bot.handlers.player import handle_player_nav_callback, set_stats_provider
from bot.keyboards.archive import (
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveRosterCallback,
    ArchiveStandingsCallback,
)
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
        # Sprint 6.3: Champion & Runner-up roster buttons
        assert any("Состав чемпионов" in t for t in btn_texts)
        assert any("Состав финалистов" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_archive_historical_champion_roster_and_cross_link(test_session_maker, monkeypatch):
    """E2E Test: User clicks Champion Roster (Bulls '96), navigates to Pippen, and returns back seamlessly."""
    async with test_session_maker() as session:
        repo = ArchiveRepository(session)
        await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

        season_repo = SeasonRosterRepository(session)
        await season_repo.save_appearances([
            TeamSeasonAppearanceDTO(
                season="1995-96", season_type="Regular Season", team_id=1610612741,
                team_name="Chicago Bulls", team_tri="CHI", player_id=255,
                player_name="Scottie Pippen", games_played=77, source="test_fixture",
                source_version="1", fetched_at=datetime(2026, 10, 6, tzinfo=timezone.utc),
                coverage_status="partial",
            ),
            TeamSeasonAppearanceDTO(
                season="1995-96", season_type="Regular Season", team_id=1610612741,
                team_name="Chicago Bulls", team_tri="CHI", player_id=893,
                player_name="Michael Jordan", games_played=82, source="test_fixture",
                source_version="1", fetched_at=datetime(2026, 10, 6, tzinfo=timezone.utc),
                coverage_status="partial",
            ),
        ])

        @asynccontextmanager
        async def local_session():
            async with test_session_maker() as read_session:
                yield read_session

        monkeypatch.setattr("bot.database.session.get_session", local_session)

        # 1. Open Bulls '96 roster
        roster_cb_data = ArchiveRosterCallback(team_id=1610612741, season_id="1995-96", decade="1990s")
        cb_roster = create_mock_callback(roster_cb_data.pack())

        await callback_archive_roster_view(cb_roster, roster_cb_data)
        assert cb_roster.answer.called

        edit_mock = cb_roster.message.edit_text if cb_roster.message.edit_text.called else cb_roster.message.edit_caption
        sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
        assert "Chicago Bulls (CHI)" in sent_text
        assert "1995-96" in sent_text
        assert "Scottie Pippen" in sent_text
        assert "Michael Jordan" in sent_text

        markup = edit_mock.call_args.kwargs.get("reply_markup")
        assert markup is not None
        buttons = [btn for row in markup.inline_keyboard for btn in row]
        pippen_btn = next((b for b in buttons if "Scottie Pippen" in b.text), None)
        assert pippen_btn is not None

        # 2. Click Scottie Pippen to open player card with hist_roster back_to context
        pnav_cb_data = PlayerNavCallback.unpack(pippen_btn.callback_data)
        assert pnav_cb_data.player_id == 255
        assert pnav_cb_data.action == "card"
        assert "hist_roster_1610612741_1995_96" in pnav_cb_data.back_to

        cb_player = create_mock_callback(pippen_btn.callback_data)
        await handle_player_nav_callback(cb_player, pnav_cb_data)
        assert cb_player.answer.called

        player_card_mock = cb_player.message.edit_caption if cb_player.message.edit_caption.called else cb_player.message.edit_text
        player_markup = player_card_mock.call_args.kwargs.get("reply_markup")
        assert player_markup is not None

        player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
        return_btn = next((b for b in player_buttons if "В ростер сезона 1995-96" in b.text), None)
        assert return_btn is not None

        # 3. Click return button and verify it routes back to historical roster
        return_cb_data = ArchiveRosterCallback.unpack(return_btn.callback_data)
        assert return_cb_data.team_id == 1610612741
        assert return_cb_data.season_id == "1995-96"

        cb_return = create_mock_callback(return_btn.callback_data)
        await callback_archive_roster_view(cb_return, return_cb_data)
        assert cb_return.answer.called


@pytest.mark.asyncio
async def test_e2e_archive_historical_runner_up_sonics_roster_lineage(test_session_maker, monkeypatch):
    """E2E Test: User clicks Runner-up Sonics '96 roster and verifies franchise lineage resolution (SEA vs OKC)."""
    @asynccontextmanager
    async def local_session():
        async with test_session_maker() as read_session:
            yield read_session

    async with test_session_maker() as session:
        await SeasonRosterRepository(session).save_appearances([
            TeamSeasonAppearanceDTO(
                season="1995-96", season_type="Regular Season", team_id=1610612760,
                team_name="Seattle SuperSonics", team_tri="SEA", player_id=56,
                player_name="Gary Payton", games_played=81, source="test_fixture",
                source_version="1", fetched_at=datetime(2026, 10, 6, tzinfo=timezone.utc),
                coverage_status="partial",
            ),
            TeamSeasonAppearanceDTO(
                season="1995-96", season_type="Regular Season", team_id=1610612760,
                team_name="Seattle SuperSonics", team_tri="SEA", player_id=431,
                player_name="Shawn Kemp", games_played=79, source="test_fixture",
                source_version="1", fetched_at=datetime(2026, 10, 6, tzinfo=timezone.utc),
                coverage_status="partial",
            ),
        ])
    monkeypatch.setattr("bot.database.session.get_session", local_session)

    roster_cb_data = ArchiveRosterCallback(team_id=1610612760, season_id="1995-96", decade="1990s")
    cb_roster = create_mock_callback(roster_cb_data.pack())

    await callback_archive_roster_view(cb_roster, roster_cb_data)
    assert cb_roster.answer.called

    edit_mock = cb_roster.message.edit_text if cb_roster.message.edit_text.called else cb_roster.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    # Must resolve to Seattle SuperSonics (SEA), NOT Oklahoma City Thunder (OKC)!
    assert "Seattle SuperSonics (SEA)" in sent_text
    assert "🟢" in sent_text
    assert "Gary Payton" in sent_text
    assert "Shawn Kemp" in sent_text


@pytest.mark.asyncio
async def test_e2e_archive_all_star_captains_draft_polymorphic_format():
    """E2E Test: All-Star Game 2020 displays Captains Draft polymorphic format with Team LeBron vs Team Giannis."""
    arch_cb_data = ArchiveNavCallback(action="all_star", season_id="2019-20", decade="2020s")
    cb_all_star = create_mock_callback(arch_cb_data.pack())

    await callback_all_star(cb_all_star, arch_cb_data)
    assert cb_all_star.answer.called

    edit_mock = cb_all_star.message.edit_text if cb_all_star.message.edit_text.called else cb_all_star.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "Матч Всех Звезд NBA (All-Star Game 2019-20)" in sent_text
    assert "Драфт капитанов (Captains Draft / Elam Ending)" in sent_text
    assert "Team LeBron" in sent_text
    assert "Team Giannis" in sent_text
    assert "157 : 155" in sent_text
    assert "Kawhi Leonard" in sent_text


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

    # 2. Stub AI Analytics extension point with integrated percentile rating
    ai_payload = await ai_service.get_ai_insight(player_id=2544, season="2024-25")
    assert isinstance(ai_payload, AIAnalyticsPayloadDTO)
    assert ai_payload.is_ai_available is True
    assert ai_payload.rating is not None
    assert ai_payload.ai_power_rating is not None
    assert ai_payload.ai_power_rating >= 40
    assert "AI-скаутинг" in ai_payload.ai_tactical_summary


@pytest.mark.asyncio
async def test_e2e_season_card_has_standings_and_playoffs_buttons(test_session_maker):
    """E2E Test: Historical season card displays [ 📊 Таблица регулярки ] and [ 🏆 Сетка плей-офф ] buttons."""
    async with test_session_maker() as session:
        repo = ArchiveRepository(session)
        await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

        cb = create_mock_callback(ArchiveNavCallback(action="season", season_id="1995-96", decade="1990s").pack())
        arch_cb_data = ArchiveNavCallback(action="season", season_id="1995-96", decade="1990s")

        await callback_archive_season(cb, arch_cb_data, repo)

    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("Таблица регулярки" in t for t in btn_texts)
    assert any("Сетка плей-офф" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_archive_standings_flow_and_return():
    """E2E Test: User views historical regular season standings and seamlessly returns to season card."""
    # 1. View Standings (Default: East conference for 1995-96 Bulls)
    cb_standings = create_mock_callback(ArchiveNavCallback(action="standings", season_id="1995-96", decade="1990s").pack())
    cb_data = ArchiveNavCallback(action="standings", season_id="1995-96", decade="1990s")

    await callback_archive_standings_view(cb_standings, cb_data)

    assert cb_standings.answer.called
    edit_mock = cb_standings.message.edit_text if cb_standings.message.edit_text.called else cb_standings.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "ТУРНИРНАЯ ТАБЛИЦА РЕГУЛЯРКИ (1995-96)" in sent_text
    assert "CHI" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("В карточку сезона 1995-96" in t for t in btn_texts)
    assert any("Запад" in t for t in btn_texts)

    # 2. Switch to West conference (SuperSonics)
    cb_west = create_mock_callback(ArchiveStandingsCallback(season_id="1995-96", conf="West", decade="1990s").pack())
    cb_west_data = ArchiveStandingsCallback(season_id="1995-96", conf="West", decade="1990s")
    await callback_archive_standings_view(cb_west, cb_west_data)
    edit_mock_west = cb_west.message.edit_text if cb_west.message.edit_text.called else cb_west.message.edit_caption
    sent_text_west = edit_mock_west.call_args.kwargs.get("text") or edit_mock_west.call_args.kwargs.get("caption") or ""
    assert "Западная конференция" in sent_text_west
    assert "SEA" in sent_text_west


@pytest.mark.asyncio
async def test_e2e_archive_playoffs_flow_and_return():
    """E2E Test: User views historical playoffs bracket summary and returns to season card."""
    cb_playoffs = create_mock_callback(ArchiveNavCallback(action="playoffs", season_id="1995-96", decade="1990s").pack())
    cb_data = ArchiveNavCallback(action="playoffs", season_id="1995-96", decade="1990s")

    await callback_archive_playoffs_view(cb_playoffs, cb_data)

    assert cb_playoffs.answer.called
    edit_mock = cb_playoffs.message.edit_text if cb_playoffs.message.edit_text.called else cb_playoffs.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "СЕТКА ПЛЕЙ-ОФФ: СЕЗОН 1995-96" in sent_text
    assert "Chicago Bulls" in sent_text
    assert "Финал NBA" in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("В карточку сезона 1995-96" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_decade_2020s_includes_2024_25_and_2025_26(test_session_maker):
    """E2E Test: Decade 2020s view includes seasons 2024-25 and 2025-26."""
    async with test_session_maker() as session:
        repo = ArchiveRepository(session)
        await repo.bulk_upsert(SAMPLE_SEASONS_DATA)

        cb = create_mock_callback(ArchiveNavCallback(action="decade", decade="2020s").pack())
        arch_cb_data = ArchiveNavCallback(action="decade", decade="2020s")

        await callback_archive_decade(cb, arch_cb_data, repo)

    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("2024-25" in t for t in btn_texts)
    assert any("2025-26" in t for t in btn_texts)
    assert any("2026-27" in t for t in btn_texts)


@pytest.mark.asyncio
async def test_e2e_archive_all_star_1984_85_drill_down_and_return():
    """E2E Test: 1984-85 ASG -> view starters & reserves -> click player (Ralph Sampson) -> card -> return."""
    # Step 1: Open 1984-85 All-Star Game
    cb_data = ArchiveNavCallback(action="all_star", season_id="1984-85", decade="1980s")
    cb_asg = create_mock_callback(cb_data.pack())

    await callback_all_star(cb_asg, cb_data)

    assert cb_asg.answer.called
    edit_mock = cb_asg.message.edit_text if cb_asg.message.edit_text.called else cb_asg.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "140 : 129" in sent_text
    assert "Ralph Sampson" in sent_text
    assert "Стартовая пятерка" in sent_text
    assert "Резервисты" in sent_text
    assert "Детальный протокол игроков матча находится в обработке." not in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]

    # Find Ralph Sampson button
    sampson_btn = next((b for b in buttons if "Ralph Sampson" in b.text), None)
    assert sampson_btn is not None

    # Step 2: Click Ralph Sampson button to view player card
    pnav_cb_data = PlayerNavCallback.unpack(sampson_btn.callback_data)
    assert pnav_cb_data.player_id == 78055
    assert pnav_cb_data.action == "card"
    assert "allstar_1984_85" in pnav_cb_data.back_to

    cb_player = create_mock_callback(sampson_btn.callback_data)
    await handle_player_nav_callback(cb_player, pnav_cb_data)

    assert cb_player.answer.called
    player_card_mock = cb_player.message.edit_caption if cb_player.message.edit_caption.called else cb_player.message.edit_text
    player_markup = player_card_mock.call_args.kwargs.get("reply_markup")
    assert player_markup is not None

    # Step 3: Verify back button "⬅️ В All-Star Game" exists and points back to 1984-85
    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "All-Star" in b.text), None)
    assert return_btn is not None

    return_cb_data = ArchiveNavCallback.unpack(return_btn.callback_data)
    assert return_cb_data.action == "all_star"
    assert return_cb_data.season_id == "1984-85"
    assert return_cb_data.decade == "1980s"

    # Step 4: Click return button and verify return to 1984-85 ASG
    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_all_star(cb_return, return_cb_data)
    assert cb_return.answer.called


@pytest.mark.asyncio
async def test_e2e_archive_all_nba_2014_15_curry_drill_down_and_return():
    """E2E Test: 2014-15 All-NBA -> view 3 teams -> click Stephen Curry -> card -> return to All-NBA."""
    # Step 1: Open 2014-15 All-NBA Teams
    cb_data = ArchiveNavCallback(action="all_nba", season_id="2014-15", decade="2010s")
    cb_all_nba = create_mock_callback(cb_data.pack())

    await callback_all_nba(cb_all_nba, cb_data)

    assert cb_all_nba.answer.called
    edit_mock = cb_all_nba.message.edit_text if cb_all_nba.message.edit_text.called else cb_all_nba.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "🥇 1-я сборная All-NBA:" in sent_text
    assert "🥈 2-я сборная All-NBA:" in sent_text
    assert "🥉 3-я сборная All-NBA:" in sent_text
    assert "Stephen Curry" in sent_text
    assert "All-NBA Guard 1" not in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    buttons = [btn for row in markup.inline_keyboard for btn in row]

    # Find Stephen Curry button
    curry_btn = next((b for b in buttons if "Stephen Curry" in b.text), None)
    assert curry_btn is not None

    # Step 2: Click Curry button
    pnav_cb_data = PlayerNavCallback.unpack(curry_btn.callback_data)
    assert pnav_cb_data.player_id == 201939
    assert pnav_cb_data.action == "card"
    assert "allnba_2014_15" in pnav_cb_data.back_to

    cb_player = create_mock_callback(curry_btn.callback_data)
    await handle_player_nav_callback(cb_player, pnav_cb_data)

    assert cb_player.answer.called
    player_card_mock = cb_player.message.edit_caption if cb_player.message.edit_caption.called else cb_player.message.edit_text
    player_markup = player_card_mock.call_args.kwargs.get("reply_markup")
    assert player_markup is not None

    # Step 3: Verify back button "⬅️ В сборные All-NBA" exists and points back to 2014-15
    player_buttons = [btn for row in player_markup.inline_keyboard for btn in row]
    return_btn = next((b for b in player_buttons if "All-NBA" in b.text), None)
    assert return_btn is not None

    return_cb_data = ArchiveNavCallback.unpack(return_btn.callback_data)
    assert return_cb_data.action == "all_nba"
    assert return_cb_data.season_id == "2014-15"
    assert return_cb_data.decade == "2010s"

    # Step 4: Click return button and verify return to 2014-15 All-NBA
    cb_return = create_mock_callback(return_btn.callback_data)
    await callback_all_nba(cb_return, return_cb_data)
    assert cb_return.answer.called


@pytest.mark.asyncio
async def test_e2e_archive_all_star_2006_07_real_rosters_and_mvp():
    """E2E Test: All-Star 2006-07 displays real Kobe Bryant MVP and real starters & reserves."""
    cb_data = ArchiveNavCallback(action="all_star", season_id="2006-07", decade="2000s")
    cb_asg = create_mock_callback(cb_data.pack())

    await callback_all_star(cb_asg, cb_data)

    assert cb_asg.answer.called
    edit_mock = cb_asg.message.edit_text if cb_asg.message.edit_text.called else cb_asg.message.edit_caption
    sent_text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""

    assert "Kobe Bryant" in sent_text
    assert "153 : 132" in sent_text
    assert "Стартовая пятерка" in sent_text
    assert "Резервисты" in sent_text
    assert "Детальный протокол игроков матча находится в обработке." not in sent_text

    markup = edit_mock.call_args.kwargs.get("reply_markup")
    assert markup is not None
    btn_texts = [btn.text for row in markup.inline_keyboard for btn in row]
    assert any("Kobe Bryant" in t for t in btn_texts)
    assert not any("All-Star 1" in t for t in btn_texts)

