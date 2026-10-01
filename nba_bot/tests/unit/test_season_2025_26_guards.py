"""Unit tests for active season 2025-26 guards and ASG_UPCOMING rules."""
import pytest

from bot.analytics.rules.all_star_history import (
    ASG_NOT_ESTABLISHED,
    ASG_UPCOMING,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.handlers.archive import (
    callback_archive_all_star,
    callback_archive_season_card,
    format_season_card_text,
)
from bot.keyboards.archive import ArchiveNavCallback
from tests.conftest import MockStatsProvider, create_mock_callback


def test_asg_upcoming_for_season_2025_26_record():
    """Verify get_all_star_history_record returns ASG_UPCOMING for 2025-26 and future seasons."""
    rec_25 = get_all_star_history_record("2025-26")
    assert rec_25 is not None
    assert rec_25.status == ASG_UPCOMING
    assert rec_25.is_cancelled is False

    rec_future = get_all_star_history_record("2026-27")
    assert rec_future is not None
    assert rec_future.status == ASG_UPCOMING


def test_asg_summary_for_2025_26_not_confused_with_pre_1951():
    """Verify get_all_star_summary does not treat 2025-26 as pre-1951."""
    summary = get_all_star_summary("2025-26")
    assert summary.season == "2025-26"
    assert summary.status == ASG_UPCOMING
    assert summary.status != ASG_NOT_ESTABLISHED


@pytest.mark.asyncio
async def test_callback_archive_all_star_2025_26_upcoming_notice():
    """Verify callback_archive_all_star shows upcoming notice for 2025-26, not 1950 Boston text."""
    cb_data = ArchiveNavCallback(action="all_star", season_id="2025-26", decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_star(cb, cb_data)

    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    assert edit_mock.called

    text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "⏳ Матч Всех Звёзд сезона 2025-26 ещё не состоялся" in text
    assert "Составы будут объявлены лигой" in text
    # Crucial: Must NOT contain the pre-1951 text!
    assert "1950" not in text
    assert "Бостон" not in text


def test_season_card_2025_26_in_progress_banner():
    """Verify format_season_card_text displays active season banner instead of generic TBDs."""
    card_text = format_season_card_text(
        season_id="2025-26",
        champion_name="TBD",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "ИТОГИ СЕЗОНА NBA 2025-26" in card_text
    assert "🏀 Сезон NBA 2025-26 находится в процессе" in card_text
    assert "Итоговые награды, чемпион и сетка плей-офф будут сформированы" in card_text
    # Should not print "Чемпион: TBD"
    assert "🥇 <b>Чемпион:</b> TBD" not in card_text
