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


def test_seasons_2024_plus_hide_awards_and_playoffs_buttons():
    """Verify that seasons >= 2024 (2024-25, 2025-26, 2026-27) hide awards and playoffs buttons."""
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        kb = get_season_card_kb(s_id, "2020s")
        flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

        assert not any("All-NBA" in t for t in flat_texts), f"{s_id} should hide All-NBA"
        assert not any("All-Defensive" in t for t in flat_texts), f"{s_id} should hide All-Defensive"
        assert not any("All-Rookie" in t for t in flat_texts), f"{s_id} should hide All-Rookie"
        assert not any("Сетка плей-офф" in t for t in flat_texts), f"{s_id} should hide Playoffs"
        assert not any("Состав" in t for t in flat_texts), f"{s_id} should hide Roster"


def test_seasons_2024_plus_leave_only_standings_asg_and_nav():
    """Verify that seasons >= 2024 contain only Standings, ASG, and navigation buttons."""
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        kb = get_season_card_kb(s_id, "2020s")
        flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

        assert any("Таблица регулярки" in t for t in flat_texts)
        assert any("All-Star Game" in t for t in flat_texts)
        assert any("К списку сезонов" in t for t in flat_texts)
        assert any("Главное меню" in t for t in flat_texts)
        assert len(flat_texts) == 4


@pytest.mark.asyncio
async def test_seasons_2024_plus_direct_playoffs_callback_shows_alert():
    """Verify direct callback for playoffs on seasons >= 2024 produces in-progress alert."""
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        cb = MagicMock()
        cb.answer = AsyncMock()
        cb.message = MagicMock()
        cb.message.answer = AsyncMock()

        cb_data = ArchivePlayoffsCallback(season_id=s_id, round_filter="finals", decade="2020s")
        await callback_archive_playoffs(cb, cb_data)

        assert any("ещё продолжается" in str(call) for call in cb.answer.call_args_list)
        assert cb.answer.call_args[1].get("show_alert") is True


@pytest.mark.asyncio
async def test_seasons_2024_plus_direct_honors_callbacks_show_alerts():
    """Verify direct callbacks for All-NBA, All-Rookie, and All-Defensive on >= 2024 produce alerts."""
    for s_id in ["2024-25", "2025-26", "2026-27"]:
        cb = MagicMock()
        cb.answer = AsyncMock()
        cb.message = MagicMock()
        cb.message.answer = AsyncMock()

        # All-NBA
        nba_data = ArchiveNavCallback(action="all_nba", season_id=s_id, decade="2020s")
        await callback_archive_all_nba(cb, nba_data)
        assert "ещё продолжается" in cb.answer.call_args[0][0]

        # All-Rookie
        cb.answer.reset_mock()
        rookie_data = ArchiveRookieCallback(season_id=s_id, decade="2020s")
        await callback_archive_all_rookie(cb, rookie_data)
        assert "ещё продолжается" in cb.answer.call_args[0][0]

        # All-Defensive
        cb.answer.reset_mock()
        def_data = ArchiveDefensiveCallback(season_id=s_id, decade="2020s")
        await callback_archive_all_defensive(cb, def_data)
        assert "ещё продолжается" in cb.answer.call_args[0][0]


def test_completed_season_2023_24_displays_full_buttons():
    """Verify completed ground-truth season 2023-24 displays All-NBA, All-Defensive, All-Rookie, and Playoffs."""
    kb = get_season_card_kb("2023-24", "2020s", champ_team_id=1610612738, champ_name="Boston Celtics")
    flat_texts = [btn.text for row in kb.inline_keyboard for btn in row]

    assert any("All-NBA" in t for t in flat_texts), "Season 2023-24 missing All-NBA"
    assert any("All-Defensive" in t for t in flat_texts), "Season 2023-24 missing All-Defensive"
    assert any("All-Rookie" in t for t in flat_texts), "Season 2023-24 missing All-Rookie"
    assert any("Сетка плей-офф" in t for t in flat_texts), "Season 2023-24 missing Playoffs"
    assert any("Таблица регулярки" in t for t in flat_texts), "Season 2023-24 missing Standings"
