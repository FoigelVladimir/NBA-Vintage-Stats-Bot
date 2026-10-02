"""Unit tests for active season 2026-27 guards, ASG_UPCOMING rules, and completed 2025-26."""
import pytest

from bot.analytics.rules.all_star_history import (
    ASG_NOT_ESTABLISHED,
    ASG_PLAYED,
    ASG_UPCOMING,
    get_all_star_history_record,
    get_all_star_summary,
)
from bot.handlers.archive import (
    callback_archive_all_star,
    format_season_card_text,
)
from bot.keyboards.archive import ArchiveNavCallback
from tests.conftest import create_mock_callback


def test_asg_upcoming_for_season_2026_27_record():
    """Verify get_all_star_history_record returns ASG_UPCOMING for seasons >= 2024."""
    rec_23 = get_all_star_history_record("2023-24")
    assert rec_23 is not None
    assert rec_23.status == ASG_PLAYED

    for s_id in ["2024-25", "2025-26", "2026-27"]:
        rec = get_all_star_history_record(s_id)
        assert rec is not None
        assert rec.status == ASG_UPCOMING
        assert rec.is_cancelled is False


def test_asg_summary_for_2026_27_not_confused_with_pre_1951():
    """Verify get_all_star_summary does not treat 2026-27 as pre-1951."""
    summary = get_all_star_summary("2026-27")
    assert summary.season == "2026-27"
    assert summary.status == ASG_UPCOMING
    assert summary.status != ASG_NOT_ESTABLISHED


@pytest.mark.asyncio
async def test_callback_archive_all_star_2026_27_upcoming_notice():
    """Verify callback_archive_all_star shows upcoming notice for 2026-27, not 1950 Boston text."""
    cb_data = ArchiveNavCallback(action="all_star", season_id="2026-27", decade="2020s")
    cb = create_mock_callback(cb_data.pack())

    await callback_archive_all_star(cb, cb_data)

    assert cb.answer.called
    edit_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    assert edit_mock.called

    text = edit_mock.call_args.kwargs.get("text") or edit_mock.call_args.kwargs.get("caption") or ""
    assert "⏳ Матч Всех Звёзд сезона 2026-27: официальный протокол ещё не зафиксирован ассоциацией" in text
    assert "Составы и результаты будут обновлены позже" in text
    # Crucial: Must NOT contain the pre-1951 text!
    assert "1950" not in text
    assert "Бостон" not in text


def test_season_card_2026_27_in_progress_banner():
    """Verify format_season_card_text displays active season banner."""
    card_text = format_season_card_text(
        season_id="2026-27",
        champion_name="TBD / In-Progress",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "ИТОГИ СЕЗОНА NBA 2026-27" in card_text
    assert "🏀 Сезон NBA 2026-27 находится в процессе. Итоговые награды лиги, чемпион и сетка плей-офф будут сформированы по завершении чемпионата." in card_text
    # Should not print "Чемпион: TBD"
    assert "🥇 <b>Чемпион:</b>" not in card_text


def test_season_card_2023_24_completed_full_card():
    """Verify ground-truth season 2023-24 displays full championship information."""
    card_text = format_season_card_text(
        season_id="2023-24",
        champion_name="Boston Celtics",
        runner_up_name="Dallas Mavericks",
        finals_score="4-1",
    )
    assert "ИТОГИ СЕЗОНА NBA 2023-24" in card_text
    assert "🥇 <b>Чемпион:</b> Boston Celtics" in card_text
    assert "🥈 <b>Финалист:</b> Dallas Mavericks" in card_text
    assert "⚔️ <b>Счет финальной серии:</b> 4-1" in card_text
    assert "в процессе" not in card_text


def test_season_card_2025_26_in_progress_banner():
    """Verify season 2025-26 displays in-progress banner."""
    card_text = format_season_card_text(
        season_id="2025-26",
        champion_name="TBD / In-Progress",
        runner_up_name="TBD",
        finals_score="TBD",
    )
    assert "🏀 Сезон NBA 2025-26 находится в процессе." in card_text
    assert "🥇 <b>Чемпион:</b>" not in card_text
