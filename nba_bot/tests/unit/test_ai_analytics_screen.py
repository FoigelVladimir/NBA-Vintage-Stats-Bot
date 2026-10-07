"""Unit tests for the integrated AI Lab (AI Analytics) screen and rating presentation."""
import time
import pytest
from aiogram.types import InlineKeyboardMarkup

from bot.keyboards.player import (
    PlayerNavCallback,
    get_ai_seasons_paginator_kb,
    get_player_ai_insight_kb,
    get_player_card_kb,
    get_player_rating_kb,
)
from bot.presentation.grid_formatter import format_ai_analytics_screen
from bot.schemas.ml_features import AIAnalyticsPayloadDTO
from bot.schemas.rating import PlayerRatingDTO, SubMetricsDTO
from bot.schemas.stats import PlayerSeasonSummaryDTO
from bot.services.cache_service import CacheService
from bot.services.percentile_rating_service import PercentileRatingService
from bot.services.stub_ai_analytics_service import StubAIAnalyticsService
from tests.conftest import MockStatsProvider


@pytest.fixture
def sample_payloads():
    """Build diverse PlayerRatingDTO and AIAnalyticsPayloadDTO across all 3 eras and positions."""
    eras_data = [
        # Retro era center (Mikan / Chamberlain)
        (
            99, "СУПЕРЗВЕЗДА", "1961-62", "📻 РЕТРО", "C", 80,
            SubMetricsDTO(scoring=99, playmaking=65, defense=95, rebounding=99, impact=99),
            "Wilt Chamberlain"
        ),
        # Classic era forward (Erving / Kareem)
        (
            96, "СУПЕРЗВЕЗДА", "1976-77", "📼 КЛАССИКА", "F", 82,
            SubMetricsDTO(scoring=95, playmaking=78, defense=90, rebounding=92, impact=97),
            "Julius Erving"
        ),
        # Modern era guard (Jordan)
        (
            98, "СУПЕРЗВЕЗДА", "1995-96", "🏀 СОВРЕМ.", "G", 82,
            SubMetricsDTO(scoring=99, playmaking=88, defense=96, rebounding=82, impact=99),
            "Michael Jordan"
        ),
        # Modern era center (Jokic)
        (
            97, "СУПЕРЗВЕЗДА", "2023-24", "🏀 СОВРЕМ.", "C", 79,
            SubMetricsDTO(scoring=96, playmaking=94, defense=85, rebounding=97, impact=98),
            "Nikola Jokic"
        ),
        # Starter forward
        (
            82, "СТАРТЕР", "2024-25", "🏀 СОВРЕМ.", "F", 75,
            SubMetricsDTO(scoring=82, playmaking=74, defense=80, rebounding=81, impact=83),
            "Solid Starter"
        ),
        # Rotation guard
        (
            72, "РОТАЦИЯ", "2024-25", "🏀 СОВРЕМ.", "G", 65,
            SubMetricsDTO(scoring=71, playmaking=72, defense=70, rebounding=65, impact=73),
            "Role Player"
        ),
        # Reserve center
        (
            58, "РЕЗЕРВ", "2024-25", "🏀 СОВРЕМ.", "C", 40,
            SubMetricsDTO(scoring=55, playmaking=48, defense=60, rebounding=64, impact=56),
            "Deep Bench"
        ),
    ]

    payloads = []
    for ovr, tier, season, era, pos, gp, metrics, name in eras_data:
        dto = PlayerRatingDTO(
            player_id=101,
            player_name=name,
            season=season,
            position=pos,
            overall=ovr,
            metrics=metrics,
            era_badge=era,
            tier_label=tier,
            games_played=gp,
            qualification_met=True,
        )
        payload = AIAnalyticsPayloadDTO(
            player_id=101,
            season=season,
            is_ai_available=True,
            rating=dto,
            ai_power_rating=ovr,
            ai_tactical_summary="Текстовый AI-скаутинг находится на этапе обучения нейросети (Этап 2). Числовой скоринг рассчитан на базе перцентилей лиги.",
        )
        payloads.append((payload, name))
    return payloads


def test_ai_analytics_screen_monospace_width_all_eras(sample_payloads):
    """Test that every line inside <pre>...</pre> is strictly <= 28-30 chars across all eras and tiers."""
    for payload, name in sample_payloads:
        screen = format_ai_analytics_screen(payload, player_name=name)
        assert "<pre>" in screen and "</pre>" in screen

        pre_start = screen.find("<pre>") + len("<pre>")
        pre_end = screen.find("</pre>")
        pre_content = screen[pre_start:pre_end].strip()

        lines = pre_content.split("\n")
        assert len(lines) >= 8

        for line in lines:
            line_len = len(line)
            assert line_len <= 30, (
                f"Line '{line}' exceeds 30 chars limit! Length: {line_len} (Player: {name}, Season: {payload.season})"
            )
            assert line_len <= 28 or "─" in line or line_len <= 30


def test_ai_analytics_screen_content_and_structure(sample_payloads):
    """Test required layout elements: header, player name, season, OVR, 5 sub-scores, report."""
    payload, name = sample_payloads[2]  # Michael Jordan
    screen = format_ai_analytics_screen(payload, player_name=name)

    assert "🧠 <b>AI LAB: АНАЛИТИЧЕСКИЙ ПРОФИЛЬ</b>" in screen
    assert f"Игрок: <b>{name}</b> (Сезон 1995-96)" in screen
    assert "⭐ OVR: 98 [СУПЕРЗВЕЗДА]" in screen
    assert "Эра: 🏀 СОВРЕМ. │ Поз: G" in screen
    assert "SCO 99" in screen
    assert "PLM 88" in screen
    assert "DEF 96" in screen
    assert "REB 82" in screen
    assert "IMP 99" in screen
    assert "Матчей в базе: 82" in screen
    assert "🤖 <b>AI Scouting Report:</b>" in screen
    assert "Текстовый AI-скаутинг находится на этапе обучения" in screen


def test_ai_analytics_screen_no_pros_and_cons_purity(sample_payloads):
    """Test complete absence of subjective textual pros/cons in formatted output."""
    for payload, name in sample_payloads:
        screen = format_ai_analytics_screen(payload, player_name=name)
        lower_screen = screen.lower()
        assert "плюсы" not in lower_screen
        assert "минусы" not in lower_screen
        assert "достоинства" not in lower_screen
        assert "недостатки" not in lower_screen


@pytest.mark.asyncio
async def test_stub_ai_analytics_service_caching_and_sub_5ms_speed():
    """Test that StubAIAnalyticsService caches AIAnalyticsPayloadDTO and returns in < 5ms."""
    mock_provider = MockStatsProvider()
    cache = CacheService()
    rating_service = PercentileRatingService(cache_service=cache, stats_provider=mock_provider)
    ai_service = StubAIAnalyticsService(
        stats_provider=mock_provider,
        rating_service=rating_service,
        cache_service=cache,
    )

    # First call: computes and caches
    payload1 = await ai_service.get_ai_insight(player_id=2544, season="2024-25")
    assert payload1.is_ai_available is True
    assert payload1.rating is not None
    assert payload1.ai_power_rating == payload1.rating.overall

    # Second call: cache hit < 5 ms
    start_time = time.perf_counter()
    payload2 = await ai_service.get_ai_insight(player_id=2544, season="2024-25")
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    assert payload2 is payload1 or payload2.rating == payload1.rating
    assert elapsed_ms < 5.0, f"Cache retrieval took {elapsed_ms:.2f} ms (expected < 5 ms)"


def test_player_card_keyboard_has_no_ovr_button_and_retains_ai_insight():
    """Test that player card keyboard has NO [ ⭐ Рейтинг OVR ] and DOES have [ 🧠 AI Аналитика ]."""
    kb: InlineKeyboardMarkup = get_player_card_kb(player_id=2544, is_active=True, season="2024-25")

    found_ovr = False
    ai_btn = None

    for row in kb.inline_keyboard:
        for btn in row:
            if "Рейтинг OVR" in btn.text:
                found_ovr = True
            if "AI Аналитика" in btn.text:
                ai_btn = btn

    assert not found_ovr, "Separate [ ⭐ Рейтинг OVR ] button MUST be removed from player card keyboard"
    assert ai_btn is not None, "Button [ 🧠 AI Аналитика ] MUST be present on player card keyboard"

    cb = PlayerNavCallback.unpack(ai_btn.callback_data)
    assert cb.action == "ai_insight"
    assert cb.player_id == 2544
    assert cb.sub_key == "2024-25"


def test_ai_insight_keyboard_navigation():
    """Test that get_player_ai_insight_kb provides change season, glossary, back and home navigation preserving back_to."""
    kb = get_player_ai_insight_kb(player_id=2544, back_to="roster", season="2024-25")
    assert len(kb.inline_keyboard) == 3, "Expected 3 rows in AI insight keyboard"

    # Row 1: Change season
    row1 = kb.inline_keyboard[0]
    assert len(row1) == 1
    assert "🗓 Сменить сезон" in row1[0].text
    cs_cb = PlayerNavCallback.unpack(row1[0].callback_data)
    assert cs_cb.action in ("ai_seasons", "ai_insight")
    assert cs_cb.player_id == 2544
    assert cs_cb.back_to == "roster"

    # Row 2: Glossary hub link
    row2 = kb.inline_keyboard[1]
    assert len(row2) == 1
    assert "💡 Справка по статам" in row2[0].text
    assert row2[0].callback_data == "glossary:hub:ai_season_2544_2024-25"

    # Row 3: Back to card and Home
    row3 = kb.inline_keyboard[2]
    assert len(row3) == 2
    assert "⬅️ В карточку игрока" in row3[0].text
    assert "🏠 Главное меню" in row3[1].text

    back_cb = PlayerNavCallback.unpack(row3[0].callback_data)
    assert back_cb.action == "card"
    assert back_cb.player_id == 2544
    assert back_cb.back_to == "roster"

    home_cb = PlayerNavCallback.unpack(row3[1].callback_data)
    assert home_cb.action == "menu"


def test_rating_metrics_tooltips_block_and_html_validity(sample_payloads):
    """Test unit requirements: tooltips block content, valid HTML tags, and pre block monospace width <= 30."""
    from bot.presentation.grid_formatter import RATING_METRICS_TOOLTIPS

    # 1. Content check for all 5 sub-metrics
    assert "📖 <b>Компоненты рейтинга:</b>" in RATING_METRICS_TOOLTIPS
    assert "• <b>SCO (Скоринг):</b> Набор очков (PTS) и эффективность бросков (TS% / FG%)" in RATING_METRICS_TOOLTIPS
    assert "• <b>PLM (Плеймейкинг):</b> Передачи (AST), чистота контроля мяча (AST/TOV)" in RATING_METRICS_TOOLTIPS
    assert "• <b>DEF (Защита):</b> Перехваты и блоки (Stocks), персональные фолы (PF)" in RATING_METRICS_TOOLTIPS
    assert "• <b>REB (Подборы):</b> Работа на щитах в атаке (OREB) и защите (DREB)" in RATING_METRICS_TOOLTIPS
    assert "• <b>IMP (Импакт):</b> Продуктивность матча Hollinger GmSc и влияние на результат" in RATING_METRICS_TOOLTIPS

    # 2. HTML tag pairing and validity check
    open_b = RATING_METRICS_TOOLTIPS.count("<b>")
    close_b = RATING_METRICS_TOOLTIPS.count("</b>")
    assert open_b == close_b and open_b == 6, f"Expected 6 pairs of <b></b> tags, got {open_b} open and {close_b} close"
    assert "<pre>" not in RATING_METRICS_TOOLTIPS, "Tooltips block must be outside <pre>"

    # 3. Presence in final screen across payloads and monospace width <= 30 inside <pre>
    for payload, name in sample_payloads:
        screen = format_ai_analytics_screen(payload, player_name=name)
        assert RATING_METRICS_TOOLTIPS in screen, f"RATING_METRICS_TOOLTIPS missing from screen for {name}"

        # Verify tooltips is placed AFTER </pre> and BEFORE AI Scouting Report
        pre_end_idx = screen.find("</pre>")
        tooltips_idx = screen.find(RATING_METRICS_TOOLTIPS)
        scout_idx = screen.find("🤖 <b>AI Scouting Report:</b>")

        assert pre_end_idx != -1 and tooltips_idx != -1 and scout_idx != -1
        assert pre_end_idx < tooltips_idx < scout_idx, "Layout order must be <pre>...</pre> -> RATING_METRICS_TOOLTIPS -> Scouting Report"

        # Check monospace constraint on every line inside <pre>
        pre_content = screen[screen.find("<pre>") + len("<pre>"):pre_end_idx].strip()
        for line in pre_content.split("\n"):
            assert len(line) <= 30, f"Line '{line}' exceeds 30 chars limit ({len(line)} chars)"


def test_ai_seasons_paginator_keyboard_structure_and_pagination():
    """Test AI Lab seasons paginator grid, pagination controls, and callback data."""
    # 1. 6 seasons (<= 8 items) -> no pagination buttons
    short_seasons = [
        PlayerSeasonSummaryDTO(season_id=f"{2020+i}-{(2021+i)%100:02d}", team_abbreviation="LAL", gp=70, pts_per_game=25.0)
        for i in range(6)
    ]
    kb_short = get_ai_seasons_paginator_kb(player_id=2544, seasons=short_seasons, page=1, page_size=8, back_to="search")
    all_btns_short = [b for row in kb_short.inline_keyboard for b in row]

    assert not any("◀️" in b.text for b in all_btns_short)
    assert not any("▶️" in b.text for b in all_btns_short)
    assert any("В карточку игрока" in b.text for b in all_btns_short)
    assert any("Главное меню" in b.text for b in all_btns_short)

    # Verify season button callback
    s_btn = next((b for b in all_btns_short if "2020-21" in b.text), None)
    assert s_btn is not None
    s_cb = PlayerNavCallback.unpack(s_btn.callback_data)
    assert s_cb.action == "ai_season_select"
    assert s_cb.season == "2020-21"
    assert s_cb.back_to == "search"

    # 2. 18 seasons (> 8 items) -> 3 pages of pagination
    long_seasons = [
        PlayerSeasonSummaryDTO(season_id=f"{2000+i}-{(2001+i)%100:02d}", team_abbreviation="NBA", gp=60, pts_per_game=20.0)
        for i in range(18)
    ]

    # Page 1
    kb_p1 = get_ai_seasons_paginator_kb(player_id=2544, seasons=long_seasons, page=1, page_size=8)
    btns_p1 = [b for row in kb_p1.inline_keyboard for b in row]
    assert any("Стр. 1/3" in b.text for b in btns_p1)
    assert any("▶️" in b.text for b in btns_p1)
    assert not any("◀️" in b.text for b in btns_p1)

    # Page 2
    kb_p2 = get_ai_seasons_paginator_kb(player_id=2544, seasons=long_seasons, page=2, page_size=8)
    btns_p2 = [b for row in kb_p2.inline_keyboard for b in row]
    assert any("Стр. 2/3" in b.text for b in btns_p2)
    assert any("◀️" in b.text for b in btns_p2)
    assert any("▶️" in b.text for b in btns_p2)

    # Page 3
    kb_p3 = get_ai_seasons_paginator_kb(player_id=2544, seasons=long_seasons, page=3, page_size=8)
    btns_p3 = [b for row in kb_p3.inline_keyboard for b in row]
    assert any("Стр. 3/3" in b.text for b in btns_p3)
    assert any("◀️" in b.text for b in btns_p3)
    assert not any("▶️" in b.text for b in btns_p3)


@pytest.mark.asyncio
@pytest.mark.archive_data
async def test_retired_legends_seasons_loading_and_deduplication(archive_database):
    """Verify that retired legends (Jordan, Shaq, Duncan) load full multi-season career stats without TOT/Career dummy rows."""
    from bot.services.nba_api_adapter import NBAApiAdapter
    adapter = NBAApiAdapter()

    # Test Michael Jordan (893)
    seasons = await adapter.get_seasons_list(893)
    assert len(seasons) >= 13, f"Expected Jordan to have >= 13 seasons, got {len(seasons)}"
    sids = [s.season_id for s in seasons]
    assert "Career" not in sids
    assert "TOT" not in sids
    assert len(sids) == len(set(sids)), "Seasons must be unique"
    assert "1995-96" in sids
    assert "1984-85" in sids

    # Verify pagination for Jordan (15 seasons -> 2 pages with page_size=8)
    kb_mj_p1 = get_ai_seasons_paginator_kb(player_id=893, seasons=seasons, page=1, page_size=8)
    btns_mj_p1 = [b for row in kb_mj_p1.inline_keyboard for b in row]
    assert any("Стр. 1/2" in b.text for b in btns_mj_p1)
    assert any("▶️" in b.text for b in btns_mj_p1)

