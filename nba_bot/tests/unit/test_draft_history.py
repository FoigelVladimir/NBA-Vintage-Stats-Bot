"""Unit tests for NBA Draft History Hub schemas, registry, formatting, and keyboards (Sprint 7.2)."""
import pytest
from unittest.mock import AsyncMock
from pydantic import ValidationError

from bot.analytics.rules.draft_history import get_historical_draft
from bot.keyboards.archive import (
    ArchiveDraftCallback,
    get_archive_draft_kb,
    get_season_card_kb,
)
from bot.keyboards.player import get_player_card_kb
from bot.presentation.grid_formatter import format_draft_page
from bot.schemas.archive import DraftPickDTO, SeasonDraftDTO
from bot.services.nba_api_adapter import NBAApiAdapter


def test_draft_dtos_immutability():
    """Verify DraftPickDTO and SeasonDraftDTO are frozen and immutable."""
    pick = DraftPickDTO(
        player_id=1642258,
        player_name="Zaccharie Risacher",
        overall_pick=1,
        round_num=1,
        team_id=1610612737,
        team_city="Atlanta",
        team_name="Hawks",
        team_tri="ATL",
        organization="JL Bourg",
    )
    assert pick.player_name == "Zaccharie Risacher"
    with pytest.raises(ValidationError):
        pick.player_name = "Mutated Name"  # type: ignore

    draft = SeasonDraftDTO(
        season="2024-25",
        draft_year=2024,
        picks=[pick],
    )
    assert len(draft.picks) == 1
    with pytest.raises(ValidationError):
        draft.draft_year = 2025  # type: ignore


def test_historical_drafts_curated_registry():
    """Verify curated fallback registry loads 1984, 1996, 2003, 2024, and 2025 drafts."""
    # 2024 Draft
    draft_24 = get_historical_draft("2024-25")
    assert draft_24 is not None
    assert draft_24.draft_year == 2024
    assert len(draft_24.picks) >= 10
    top_picks_24 = [p.player_name for p in draft_24.picks[:4]]
    assert "Zaccharie Risacher" in top_picks_24[0]
    assert "Sarr" in top_picks_24[1]
    assert "Reed Sheppard" in top_picks_24[2]
    assert "Stephon Castle" in top_picks_24[3]

    # 2025 Draft (Flagg, Harper, Edgecombe)
    draft_25 = get_historical_draft("2025-26")
    assert draft_25 is not None
    assert draft_25.draft_year == 2025
    top_picks_25 = [p.player_name for p in draft_25.picks[:3]]
    assert "Cooper Flagg" in top_picks_25[0]
    assert "Dylan Harper" in top_picks_25[1]
    assert "Edgecombe" in top_picks_25[2]

    # 2003 Draft (LeBron James)
    draft_03 = get_historical_draft("2003-04")
    assert draft_03 is not None
    assert draft_03.picks[0].player_name == "LeBron James"

    # 1984 Draft (Hakeem, Jordan)
    draft_84 = get_historical_draft("1984-85")
    assert draft_84 is not None
    assert draft_84.picks[0].player_name == "Hakeem Olajuwon"
    assert draft_84.picks[2].player_name == "Michael Jordan"


def test_format_draft_page_monospace_line_width():
    """Verify that every line inside <pre>...</pre> block is strictly 28 characters wide."""
    draft = get_historical_draft("2024-25")
    assert draft is not None

    output = format_draft_page(draft=draft, round_num=1, page=1, per_page=10)
    assert "🎓 <b>ДРАФТ NBA 2024 (Раунд 1)</b>" in output
    assert "<pre>" in output
    assert "</pre>" in output

    # Extract lines inside <pre>
    pre_content = output.split("<pre>\n")[1].split("\n</pre>")[0]
    lines = pre_content.split("\n")

    for line in lines:
        assert len(line) == 28, f"Line '{line}' has length {len(line)}, expected strictly 28 characters"


def test_format_draft_page_pagination_and_rounds():
    """Verify pagination slices picks correctly across pages and round filters."""
    draft = get_historical_draft("2024-25")
    assert draft is not None

    page_1 = format_draft_page(draft=draft, round_num=1, page=1, per_page=10)
    page_2 = format_draft_page(draft=draft, round_num=1, page=2, per_page=10)

    # Page 1 contains pick #1
    assert "│ 1  Z.Risacher   ATL" in page_1
    # Page 2 does not contain pick #1, but contains pick #12 Topic and #17 Knecht
    assert "│ 1  Z.Risacher" not in page_2
    assert "│ 12 N.Topic" in page_2
    assert "│ 17 D.Knecht" in page_2

    # Round 2 contains pick #31
    round_2 = format_draft_page(draft=draft, round_num=2, page=1, per_page=10)
    assert "Раунд 2" in round_2
    assert "│ 31 J.Mogbo      TOR" in round_2


def test_get_archive_draft_kb_structure():
    """Verify get_archive_draft_kb builds round toggles, pagination, and player buttons."""
    draft = get_historical_draft("2024-25")
    assert draft is not None

    kb = get_archive_draft_kb(
        season_id="2024-25",
        draft=draft,
        round_num=1,
        page=1,
        decade="2020s",
        per_page=10,
    )
    rows = kb.inline_keyboard

    # Row 1: Round switches (Round 1 is active with 🔹, Round 2 is inactive)
    assert len(rows[0]) == 2
    assert "🔹 Раунд 1" in rows[0][0].text
    assert "Раунд 2" in rows[0][1].text

    # Row 2: Pagination controls
    assert len(rows[1]) == 3
    assert "◀️ Пред" in rows[1][0].text
    assert "Стр. 1/" in rows[1][1].text
    assert "След ▶️" in rows[1][2].text

    # Next rows: Player buttons (paired 2 per row)
    player_buttons = [btn for row in rows[2:-1] for btn in row]
    assert len(player_buttons) >= 5
    assert any("Zaccharie Risacher" in btn.text for btn in player_buttons)
    # Check callback_data back_to parameter
    sample_btn = [btn for btn in player_buttons if "Zaccharie Risacher" in btn.text][0]
    assert "draft_2024_25_1_1" in sample_btn.callback_data

    # Last row: Back to season and main menu
    nav_row = rows[-1]
    assert any("В карточку сезона" in btn.text for btn in nav_row)
    assert any("Главное меню" in btn.text for btn in nav_row)


@pytest.mark.asyncio
async def test_nba_api_adapter_get_draft_history_caching():
    """Verify NBAApiAdapter.get_draft_history queries and caches under stats:draft:{season}."""
    adapter = NBAApiAdapter()
    adapter.cache = AsyncMock()
    adapter.cache.get.return_value = None

    draft = await adapter.get_draft_history("2024-25")
    assert draft is not None
    assert draft.draft_year == 2024

    # Verify cache get was checked
    adapter.cache.get.assert_awaited_once_with("stats:draft:2024-25")
    # Verify cache set was called with ttl=None
    adapter.cache.set.assert_awaited_once_with(
        "stats:draft:2024-25",
        draft.model_dump(),
        ttl=None,
    )


def test_season_card_kb_has_draft_button_for_completed_seasons():
    """Verify season card keyboard includes draft button for completed seasons and isolates active season."""
    # 2024-25 has draft button
    kb_24 = get_season_card_kb("2024-25", "2020s")
    buttons_24 = [btn.text for row in kb_24.inline_keyboard for btn in row]
    assert "🎓 Драфт года" in buttons_24

    # 2025-26 has draft button
    kb_25 = get_season_card_kb("2025-26", "2020s")
    buttons_25 = [btn.text for row in kb_25.inline_keyboard for btn in row]
    assert "🎓 Драфт года" in buttons_25

    # 2026-27 (active/preseason) does NOT have draft button
    kb_26 = get_season_card_kb("2026-27", "2020s")
    buttons_26 = [btn.text for row in kb_26.inline_keyboard for btn in row]
    assert "🎓 Драфт года" not in buttons_26


def test_player_card_back_to_draft_button():
    """Verify player card back button properly returns to draft screen when back_to is draft_*."""
    kb = get_player_card_kb(player_id=1642258, is_active=True, back_to="draft_2024_25_1_1")
    nav_btn = kb.inline_keyboard[-1][0]

    assert nav_btn.text == "⬅️ В драфт 2024-25"
    cb = ArchiveDraftCallback.unpack(nav_btn.callback_data)
    assert cb.season_id == "2024-25"
    assert cb.round_num == 1
    assert cb.page == 1
    assert cb.decade == "2020s"
