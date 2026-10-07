"""Unit tests for stats calculations, parsing, and pagination logic."""
import pytest
from bot.keyboards.player import get_seasons_paginator_kb
from bot.schemas.stats import (
    GameLogEntryDTO,
    PlayerAdvancedStatsDTO,
    PlayerBioDTO,
    PlayerCareerStatsDTO,
    PlayerSeasonSummaryDTO,
)
from bot.services.nba_api_adapter import convert_height, convert_weight, format_draft


def test_height_conversion():
    """Verify height conversion from imperial feet-inches to metric and imperial string."""
    assert convert_height("6-9") == "2.06 м (6'9\")"
    assert convert_height("6-8") == "2.03 м (6'8\")"
    assert convert_height("6-0") == "1.83 м (6'0\")"
    assert convert_height(None) == "N/A"
    assert convert_height("invalid") == "invalid"


def test_weight_conversion():
    """Verify weight conversion from lbs to kg."""
    assert convert_weight("250") == "113 кг (250 lbs)"
    assert convert_weight("225") == "102 кг (225 lbs)"
    assert convert_weight(None) == "N/A"


def test_format_draft():
    """Verify draft display formatting."""
    assert format_draft(2003, 1, 1) == "2003 г., Раунд 1, Пик 1"
    assert format_draft(None, None, None) == "Не выбран на драфте"
    assert format_draft("Undrafted", 0, 0) == "Не выбран на драфте"


def test_true_shooting_percentage_calculation():
    """Verify formula: TS% = PTS / (2 * (FGA + 0.44 * FTA))."""
    pts = 30.0
    fga = 18.0
    fta = 8.0
    ts_denominator = 2.0 * (fga + (0.44 * fta))
    ts_pct = pts / ts_denominator
    # Expected: 30 / (2 * (18 + 3.52)) = 30 / 43.04 = 0.69702...
    assert round(ts_pct, 3) == 0.697


def test_seasons_pagination_single_page():
    """Verify pagination keyboard with 5 seasons fits on a single page without next/prev buttons."""
    seasons = [
        PlayerSeasonSummaryDTO(season_id=f"{2020+i}-{(2021+i)%100:02d}", team_abbreviation="LAL", gp=70, pts_per_game=25.0, reb_per_game=6.0, ast_per_game=7.0)
        for i in range(5)
    ]
    kb = get_seasons_paginator_kb(player_id=2544, seasons=seasons, page=1, page_size=8)
    all_buttons = [btn for row in kb.inline_keyboard for btn in row]

    # No pagination navigation buttons
    assert not any("◀️" in btn.text for btn in all_buttons)
    assert not any("▶️" in btn.text for btn in all_buttons)
    # Has back button
    assert any("Назад" in btn.text for btn in all_buttons)


def test_seasons_pagination_multi_page():
    """Verify pagination keyboard with 20 seasons generates correct pages and navigation."""
    seasons = [
        PlayerSeasonSummaryDTO(season_id=f"{2000+i}-{(2001+i)%100:02d}", team_abbreviation="NBA", gp=60, pts_per_game=20.0, reb_per_game=5.0, ast_per_game=5.0)
        for i in range(20)
    ]
    # Page 1 (items 0 to 7)
    kb_p1 = get_seasons_paginator_kb(player_id=2544, seasons=seasons, page=1, page_size=8)
    buttons_p1 = [btn for row in kb_p1.inline_keyboard for btn in row]
    assert any("Стр. 1/3" in btn.text for btn in buttons_p1)
    assert any("След. ▶️" in btn.text for btn in buttons_p1)
    assert not any("◀️ Пред." in btn.text for btn in buttons_p1)

    # Page 2 (items 8 to 15)
    kb_p2 = get_seasons_paginator_kb(player_id=2544, seasons=seasons, page=2, page_size=8)
    buttons_p2 = [btn for row in kb_p2.inline_keyboard for btn in row]
    assert any("Стр. 2/3" in btn.text for btn in buttons_p2)
    assert any("◀️ Пред." in btn.text for btn in buttons_p2)
    assert any("След. ▶️" in btn.text for btn in buttons_p2)

    # Page 3 (items 16 to 19 - last page)
    kb_p3 = get_seasons_paginator_kb(player_id=2544, seasons=seasons, page=3, page_size=8)
    buttons_p3 = [btn for row in kb_p3.inline_keyboard for btn in row]
    assert any("Стр. 3/3" in btn.text for btn in buttons_p3)
    assert any("◀️ Пред." in btn.text for btn in buttons_p3)
    assert not any("След. ▶️" in btn.text for btn in buttons_p3)


def test_stats_dtos_immutability():
    """Verify DTO instances are frozen and immutable (prevent accidental runtime tampering)."""
    bio = PlayerBioDTO(
        player_id=2544,
        name="LeBron James",
        photo_url="https://cdn.nba.com/headshots/nba/latest/1040x760/2544.png"
    )
    with pytest.raises(Exception):
        bio.name = "Modified Name"  # Frozen instance error
