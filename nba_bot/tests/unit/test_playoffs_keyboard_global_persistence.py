"""Unit tests for global persistence of playoffs keyboard rounds across all 80 NBA seasons (1946–2026)."""
from unittest.mock import AsyncMock, patch
import pytest

from bot.analytics.rules.playoffs_history import build_playoffs_summary
from tests.fixtures.seed_archive_data import HISTORICAL_SEASONS
from bot.archive.handlers import callback_archive_playoffs
from bot.archive.keyboards import (
    ArchivePlayoffsCallback,
    get_archive_playoffs_kb,
)
from bot.schemas.archive import PlayoffsSeriesEntryDTO


HISTORICAL_SEASONS_MAP = {s["season_id"]: s for s in HISTORICAL_SEASONS}


def _get_season_playoffs_summary(season_id: str):
    info = HISTORICAL_SEASONS_MAP.get(season_id, {})
    champ = info.get("champion_name", "Champion")
    runner = info.get("runner_up_name", "Runner Up")
    score = info.get("finals_score", "4-2")
    return build_playoffs_summary(season_id, champ, runner, score)


def _extract_round_buttons(kb) -> list[tuple[str, str]]:
    """Extract (round_filter, button_text) for all playoff round stage buttons in the keyboard."""
    round_buttons = []
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data and btn.callback_data.startswith("arch_po:"):
                cb_data = ArchivePlayoffsCallback.unpack(btn.callback_data)
                round_buttons.append((cb_data.round_filter, btn.text))
    return round_buttons


@pytest.mark.parametrize(
    "season_id",
    [
        "1948-49",  # Early BAA/NBA era
        "1959-60",  # Bill Russell Celtics dynasty era
        "1973-74",  # Pre-1974 division/conference expansion era
        "1995-96",  # 72-10 Bulls modern 16-team era
        "2016-17",  # Modern 2010s era
        "2024-25",  # Current contemporary era
    ],
)
def test_playoffs_keyboard_rounds_never_shrink_on_any_stage(season_id: str):
    """Verify that switching to ANY round retains the exact set of stages and buttons never disappear."""
    summary = _get_season_playoffs_summary(season_id)
    assert len(summary.series) > 0, f"No series found for {season_id}"

    # 1. Initial keyboard at finals
    kb_initial = get_archive_playoffs_kb(
        season_id=season_id,
        current_round="finals",
        decade="1990s",
        all_season_series=summary.series,
    )
    initial_rounds = _extract_round_buttons(kb_initial)
    assert len(initial_rounds) >= 2, f"Too few round buttons for {season_id}: {initial_rounds}"

    start_year = int(season_id.split("-")[0])

    # 2. Modern era must always have strictly 4 rounds
    if start_year >= 1983:
        round_slugs = [r[0] for r in initial_rounds]
        assert round_slugs == ["round1", "semis", "conf_finals", "finals"]

    # 3. Finals and Semifinals must never be absent in any era
    initial_texts = [r[1] for r in initial_rounds]
    assert any("Финал" in t for t in initial_texts), f"Finals missing in initial kb for {season_id}"
    assert any("Полуфиналы" in t for t in initial_texts), f"Semifinals missing in initial kb for {season_id}"

    # 4. Iterate over every available round button and switch to it
    for target_round, _ in initial_rounds:
        switched_kb = get_archive_playoffs_kb(
            season_id=season_id,
            current_round=target_round,
            decade="1990s",
            all_season_series=summary.series,
        )
        switched_rounds = _extract_round_buttons(switched_kb)

        # Set of rounds must NOT decrease or change
        assert len(switched_rounds) == len(initial_rounds), (
            f"Button count changed when switching to '{target_round}' in {season_id}: "
            f"{len(switched_rounds)} != {len(initial_rounds)}"
        )

        switched_slugs = [r[0] for r in switched_rounds]
        assert switched_slugs == [r[0] for r in initial_rounds]

        # Active round button MUST be marked with 🔹
        active_btn_text = next(text for slug, text in switched_rounds if slug == target_round)
        assert active_btn_text.startswith("🔹"), (
            f"Active round '{target_round}' in {season_id} not highlighted: '{active_btn_text}'"
        )

        # Non-active buttons must NOT have 🔹
        for slug, text in switched_rounds:
            if slug != target_round:
                assert not text.startswith("🔹"), (
                    f"Inactive round '{slug}' was mistakenly highlighted: '{text}'"
                )

        # Navigation buttons must be intact
        all_texts = [btn.text for row in switched_kb.inline_keyboard for btn in row]
        assert any(f"В карточку сезона {season_id}" in t for t in all_texts)
        assert any("Главное меню" in t for t in all_texts)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "season_id",
    [
        "1954-55",
        "1974-75",
        "1995-96",
        "2023-24",
    ],
)
async def test_callback_archive_playoffs_preserves_all_stages(season_id: str):
    """Verify that callback_archive_playoffs handler passes full series and keeps all round buttons."""
    summary = _get_season_playoffs_summary(season_id)

    callback = AsyncMock()
    callback.message = AsyncMock()
    callback.message.photo = None

    with patch("bot.archive.handlers.stats_provider.get_playoffs_summary", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = summary

        cb_data = ArchivePlayoffsCallback(
            season_id=season_id,
            round_filter="semis",
            decade="1990s",
        )
        await callback_archive_playoffs(callback, cb_data)

        assert callback.message.edit_text.called or callback.message.edit_caption.called
        call_args = callback.message.edit_text.call_args or callback.message.edit_caption.call_args
        reply_markup = call_args.kwargs.get("reply_markup")
        assert reply_markup is not None

        round_buttons = _extract_round_buttons(reply_markup)
        assert len(round_buttons) >= 2

        # Semis must be active with 🔹
        semis_btn = next((text for slug, text in round_buttons if slug == "semis"), None)
        assert semis_btn is not None
        assert semis_btn.startswith("🔹")

        # Finals button must still be present on screen
        finals_btn = next((text for slug, text in round_buttons if slug == "finals"), None)
        assert finals_btn is not None
        assert "Финал" in finals_btn
