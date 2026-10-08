"""Unit tests for season 2026-27 button isolation and callback guards."""
from unittest.mock import AsyncMock, MagicMock
import pytest

from bot.keyboards.archive import (
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveRookieCallback,
    ArchiveDefensiveCallback,
    get_season_card_kb,
)
from bot.handlers.archive import (
    callback_archive_all_nba,
    callback_archive_all_rookie,
    callback_archive_all_defensive,
    callback_archive_playoffs,
)


def test_season_2026_27_hides_awards_and_playoffs_buttons():
    """Verify that season 2026-27 card hides All-NBA, All-Defensive, All-Rookie, and Playoffs buttons."""
    kb = get_season_card_kb("2026-27", "2020s")
    flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

    assert not any("All-NBA" in t for t in flat_texts)
    assert not any("All-Defensive" in t for t in flat_texts)
    assert not any("All-Rookie" in t for t in flat_texts)
    assert not any("Сетка плей-офф" in t for t in flat_texts)
    assert not any("Состав" in t for t in flat_texts)


def test_season_2026_27_leaves_only_standings_asg_and_nav():
    """Verify that season 2026-27 card contains only Standings, ASG, and navigation buttons."""
    kb = get_season_card_kb("2026-27", "2020s")
    flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

    assert any("Таблица регулярки" in t for t in flat_texts)
    assert any("All-Star Game" in t for t in flat_texts)
    assert any("К списку сезонов" in t for t in flat_texts)
    assert any("Главное меню" in t for t in flat_texts)
    assert "🎓 Драфт года" in flat_texts
    assert not any("All-NBA" in t or "All-Defensive" in t or "All-Rookie" in t or "Сетка плей-офф" in t for t in flat_texts)


@pytest.mark.asyncio
async def test_season_2026_27_direct_playoffs_callback_shows_alert():
    """Verify direct callback for playoffs on season 2026-27 produces in-progress alert."""
    cb = MagicMock()
    cb.answer = AsyncMock()
    cb.message = MagicMock()
    cb.message.answer = AsyncMock()

    cb_data = ArchivePlayoffsCallback(season_id="2026-27", round_filter="finals", decade="2020s")
    await callback_archive_playoffs(cb, cb_data)

    assert any("ещё продолжается" in str(call) for call in cb.answer.call_args_list)
    assert cb.answer.call_args[1].get("show_alert") is True


@pytest.mark.asyncio
async def test_season_2026_27_direct_honors_callbacks_show_alerts():
    """Verify direct callbacks for All-NBA, All-Rookie, and All-Defensive on 2026-27 produce alerts."""
    cb = MagicMock()
    cb.answer = AsyncMock()
    cb.message = MagicMock()
    cb.message.answer = AsyncMock()

    # All-NBA
    nba_data = ArchiveNavCallback(action="all_nba", season_id="2026-27", decade="2020s")
    await callback_archive_all_nba(cb, nba_data)
    assert "ещё продолжается" in cb.answer.call_args[0][0]

    # All-Rookie
    cb.answer.reset_mock()
    rookie_data = ArchiveRookieCallback(season_id="2026-27", decade="2020s")
    await callback_archive_all_rookie(cb, rookie_data)
    assert "ещё продолжается" in cb.answer.call_args[0][0]

    # All-Defensive
    cb.answer.reset_mock()
    def_data = ArchiveDefensiveCallback(season_id="2026-27", decade="2020s")
    await callback_archive_all_defensive(cb, def_data)
    assert "ещё продолжается" in cb.answer.call_args[0][0]


def test_completed_seasons_2024_25_and_2025_26_display_full_buttons():
    """Verify completed seasons 2024-25 and 2025-26 display All-NBA, All-Defensive, All-Rookie, and Playoffs."""
    for s_id, c_name in [("2024-25", "Oklahoma City Thunder"), ("2025-26", "Oklahoma City Thunder")]:
        kb = get_season_card_kb(s_id, "2020s", champ_team_id=1, champ_name=c_name)
        flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

        assert any("All-NBA" in t for t in flat_texts), f"Season {s_id} missing All-NBA"
        assert any("All-Defensive" in t for t in flat_texts), f"Season {s_id} missing All-Defensive"
        assert any("All-Rookie" in t for t in flat_texts), f"Season {s_id} missing All-Rookie"
        assert any("Сетка плей-офф" in t for t in flat_texts), f"Season {s_id} missing Playoffs"
        assert any("Таблица регулярки" in t for t in flat_texts), f"Season {s_id} missing Standings"
