"""Unit tests for Sprint 6.6 USG% and Accessible Metrics Tooltips in Player Cards."""
import pytest

from bot.players.handlers import (
    METRICS_TOOLTIPS_BLOCK,
    format_advanced_stats,
    format_bio_summary,
    format_player_card_text,
)
from bot.players.keyboards import PlayerNavCallback, get_advanced_stats_kb, get_player_card_kb
from bot.presentation.grid_formatter import format_pct_val
from bot.schemas.stats import (
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonStatsDTO,
)


@pytest.fixture
def mock_curry_bio() -> PlayerBioDTO:
    return PlayerBioDTO(
        player_id=201939,
        name="Stephen Curry",
        jersey_number="30",
        position="G",
        height="6-2",
        weight="185",
        draft="2009 R1 Pick 7",
        is_active=True,
        team_name="Golden State Warriors",
        photo_url="https://cdn.nba.com/headshots/nba/latest/1040x760/201939.png",
    )


@pytest.fixture
def mock_curry_season_stats() -> PlayerSeasonStatsDTO:
    return PlayerSeasonStatsDTO(
        season="2024-25",
        team_abbreviation="GSW",
        gp=50,
        min_per_game=32.4,
        pts_per_game=26.4,
        reb_per_game=4.5,
        ast_per_game=5.1,
        stl_per_game=0.7,
        blk_per_game=0.4,
        tov_per_game=2.2,
        fg_pct=0.485,
        fg3_pct=0.412,
        ft_pct=0.915,
        plus_minus_per_game=4.8,
    )


@pytest.fixture
def mock_curry_adv_stats() -> PlayerAdvancedStatsDTO:
    return PlayerAdvancedStatsDTO(
        player_id=201939,
        season="2024-25",
        true_shooting_pct=0.645,
        effective_fg_pct=0.585,
        offensive_rating=118.5,
        defensive_rating=110.2,
        net_rating=8.3,
        pie=0.165,
        usg_pct=29.2,
        ast_to_tov_ratio=2.32,
        game_score=20.5,
        plus_minus=4.8,
        on_court_net_rating=8.4,
        off_court_net_rating=0.0,
        on_off_differential=8.4,
    )


def test_player_card_includes_usg_pct(
    mock_curry_bio: PlayerBioDTO,
    mock_curry_season_stats: PlayerSeasonStatsDTO,
    mock_curry_adv_stats: PlayerAdvancedStatsDTO,
):
    """Test 1: Verify presence of USG% in the primary header line of player card."""
    card_text = format_player_card_text(
        bio=mock_curry_bio,
        season_stats=mock_curry_season_stats,
        adv_stats=mock_curry_adv_stats,
    )

    # Expected line pattern: ⏱ XX.X MIN │ +/- +X.X │ USG% XX.X%
    assert "⏱ <b>32.4 MIN</b>" in card_text
    assert "+/- <b>+4.8</b>" in card_text
    assert "USG% <b>29.2%</b>" in card_text


def test_player_card_includes_metrics_tooltips_block(
    mock_curry_bio: PlayerBioDTO,
    mock_curry_season_stats: PlayerSeasonStatsDTO,
    mock_curry_adv_stats: PlayerAdvancedStatsDTO,
):
    """Test 2: Verify presence of concise metrics tooltip block in current season card."""
    card_text = format_player_card_text(
        bio=mock_curry_bio,
        season_stats=mock_curry_season_stats,
        adv_stats=mock_curry_adv_stats,
    )

    assert "💡 <b>Краткая справка:</b>" in card_text
    assert "• <b>USG%</b> — доля завершённых атак команды" in card_text
    assert "• <b>TS%</b> — эффективность бросков" in card_text
    assert "• <b>eFG%</b> — эффективность бросков с дуги" in card_text
    assert "• <b>GmSc</b> — продуктивность по протоколу матча" in card_text
    assert "• <b>AST/TOV</b> — число передач на потерю" in card_text
    assert "• <b>+/-</b> — баланс очков команды" in card_text


def test_advanced_stats_includes_metrics_tooltips_block(
    mock_curry_bio: PlayerBioDTO,
    mock_curry_season_stats: PlayerSeasonStatsDTO,
    mock_curry_adv_stats: PlayerAdvancedStatsDTO,
):
    """Test 3: Verify presence of metrics tooltip block in Advanced Stats view."""
    adv_text = format_advanced_stats(
        bio=mock_curry_bio,
        season_stats=mock_curry_season_stats,
        adv=mock_curry_adv_stats,
    )

    assert "РАСШИРЕННАЯ СТАТИСТИКА" in adv_text
    assert "USG% (Usage Rate):" in adv_text
    assert "29.2%" in adv_text
    assert "💡 <b>Краткая справка:</b>" in adv_text
    assert METRICS_TOOLTIPS_BLOCK in adv_text


def test_format_pct_val_validation_for_usg():
    """Test 4: Verify format_pct_val behavior with ratio, percentage, and None values."""
    assert format_pct_val(29.2).strip() == "29.2%"
    assert format_pct_val(0.292).strip() == "29.2%"
    assert format_pct_val(35.0).strip() == "35.0%"
    assert format_pct_val(None) == "—"
    assert format_pct_val(float("nan")) == "—"


def test_player_card_safe_handling_inactive_and_missing_usg():
    """Test 5: Verify safe rendering when player is retired or has no advanced stats (no crash)."""
    # Retired player with career stats
    career_stats = PlayerCareerStatsDTO(
        player_id=101,
        gp_total=1000,
        pts_total=25000,
        pts_per_game=25.0,
        reb_per_game=6.0,
        ast_per_game=5.0,
        stl_per_game=1.2,
        blk_per_game=0.8,
        fg_pct=0.490,
        fg3_pct=0.330,
        ft_pct=0.820,
    )
    inactive_bio = PlayerBioDTO(
        player_id=101,
        name="Reggie Miller",
        nba_status="retired",
        jersey_number="31",
        position="G",
        height="6-7",
        weight="195",
        draft="1987 R1 Pick 11",
        is_active=False,
        team_name="",
        photo_url="https://cdn.nba.com/headshots/nba/latest/1040x760/101.png",
    )

    text = format_player_card_text(
        bio=inactive_bio,
        career_stats=career_stats,
    )
    assert "Завершил карьеру" in text and "Статус:" not in text
    assert "🏆 <b>Статистика за всю карьеру (1,000 матчей):</b>" in text
    # Should not crash and should format cleanly without season header
    assert "Текущий сезон" not in text


def test_glossary_button_in_keyboards():
    """Test 6: Verify presence of '💡 Справка по статам' button in navigation keyboards."""
    card_kb = get_player_card_kb(player_id=201939, is_active=True)
    card_glossary_btns = [
        btn for row in card_kb.inline_keyboard for btn in row if "Справка по статам" in btn.text
    ]
    assert len(card_glossary_btns) == 1
    cb = PlayerNavCallback.unpack(card_glossary_btns[0].callback_data)
    assert cb.action == "glossary"
    assert cb.player_id == 201939

    adv_kb = get_advanced_stats_kb(player_id=201939)
    adv_glossary_btns = [
        btn for row in adv_kb.inline_keyboard for btn in row if "Справка по статам" in btn.text
    ]
    assert len(adv_glossary_btns) == 1
    adv_cb = PlayerNavCallback.unpack(adv_glossary_btns[0].callback_data)
    assert adv_cb.action == "glossary"
    assert adv_cb.player_id == 201939
