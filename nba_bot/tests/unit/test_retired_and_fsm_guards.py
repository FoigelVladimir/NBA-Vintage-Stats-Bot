"""Unit tests for forced retired player statuses, comparison keyboard badges, and FSM navigation guards."""
from unittest.mock import AsyncMock, MagicMock
import pytest
from aiogram.fsm.context import FSMContext

from bot.database.models import Player
from bot.database.repositories.player import FORCED_RETIRED_PLAYER_IDS, PlayerRepository
from bot.handlers.player import format_game_log
from bot.keyboards.player import get_compare_candidates_kb
from bot.schemas.stats import PlayerBioDTO, GameLogEntryDTO
from bot.services.player_search import PlayerSearchService
from bot.handlers.compare import handle_second_player_input, ComparisonState


def test_chris_paul_and_veterans_in_forced_retired_ids():
    """Verify Chris Paul (id=101108) and key veterans are in FORCED_RETIRED_PLAYER_IDS."""
    assert 101108 in FORCED_RETIRED_PLAYER_IDS, "Chris Paul must be in FORCED_RETIRED_PLAYER_IDS"
    assert 2546 in FORCED_RETIRED_PLAYER_IDS, "Carmelo Anthony must be in FORCED_RETIRED_PLAYER_IDS"
    assert 201933 in FORCED_RETIRED_PLAYER_IDS, "Blake Griffin must be in FORCED_RETIRED_PLAYER_IDS"
    assert 200765 in FORCED_RETIRED_PLAYER_IDS, "Rajon Rondo must be in FORCED_RETIRED_PLAYER_IDS"
    assert 201565 in FORCED_RETIRED_PLAYER_IDS, "Derrick Rose must be in FORCED_RETIRED_PLAYER_IDS"


def test_player_search_service_forces_is_active_false_for_veterans():
    """Verify PlayerSearchService overrides is_active to False for forced retired player IDs."""
    service = PlayerSearchService([
        {"id": 101108, "full_name": "Chris Paul", "is_active": True},
        {"id": 2544, "full_name": "LeBron James", "is_active": True},
    ])
    cp3 = next(p for p in service.players if p["id"] == 101108)
    assert cp3["is_active"] is False, "Chris Paul must have is_active=False"

    lbj = next(p for p in service.players if p["id"] == 2544)
    assert lbj["is_active"] is True, "LeBron James must remain is_active=True"


def test_compare_candidates_keyboard_prefixes_active_and_retired_badges():
    """Verify get_compare_candidates_kb prefixes 🟢 for active and ⚪️ for retired players."""
    candidates = [
        {"id": 2544, "full_name": "LeBron James", "is_active": True},
        {"id": 101108, "full_name": "Chris Paul", "is_active": False},
        {"id": 893, "full_name": "Michael Jordan", "is_active": False},
    ]
    kb = get_compare_candidates_kb(player1_id=201939, candidates=candidates)
    button_texts = [btn.text for row in kb.inline_keyboard for btn in row]

    assert "🟢 LeBron James" in button_texts
    assert "⚪️ Chris Paul" in button_texts
    assert "⚪️ Michael Jordan" in button_texts


def test_game_log_header_adapts_for_retired_veterans():
    """Verify format_game_log displays '📜 ЗАКЛЮЧИТЕЛЬНЫЕ МАТЧИ КАРЬЕРЫ' when is_active is False."""
    entry = GameLogEntryDTO(
        game_date="2024-04-14",
        matchup="GSW vs UTA",
        wl="W",
        pts=15,
        reb=5,
        ast=8,
        fg_pct=0.50,
        season_id="2023-24",
    )

    # Retired veteran
    bio_retired = PlayerBioDTO(
        player_id=101108,
        name="Chris Paul",
        position="G",
        jersey_number="3",
        team_name="Golden State Warriors",
        height="6-0",
        weight="175",
        draft="2005 R1 Pick 4",
        photo_url="https://example.com/cp3.png",
        is_active=False,
    )
    rendered_retired = format_game_log(bio_retired, [entry])
    assert "📜 <b>ЗАКЛЮЧИТЕЛЬНЫЕ МАТЧИ КАРЬЕРЫ: Chris Paul</b>" in rendered_retired
    assert "📅 <b>ПОСЛЕДНИЕ МАТЧИ" not in rendered_retired

    # Active player
    bio_active = bio_retired.model_copy(update={"name": "Stephen Curry", "is_active": True})
    rendered_active = format_game_log(bio_active, [entry])
    assert "📅 <b>ПОСЛЕДНИЕ МАТЧИ: Stephen Curry</b>" in rendered_active


@pytest.mark.asyncio
async def test_comparison_fsm_cleared_on_system_menu_buttons():
    """Verify inputting system menu buttons like '🏀 Команды' or '📦 Архив сезонов' clears FSM and redirects."""
    state = MagicMock(spec=FSMContext)
    state.clear = AsyncMock()
    state.get_data = AsyncMock(return_value={"player1_id": 2544})

    msg_teams = MagicMock()
    msg_teams.text = "🏀 Команды"
    msg_teams.answer = AsyncMock()

    await handle_second_player_input(msg_teams, state)

    # State must be cleared without running player search on "Команды"
    state.clear.assert_called_once()

    # Repeat for '📦 Архив сезонов'
    state.clear.reset_mock()
    msg_archive = MagicMock()
    msg_archive.text = "📦 Архив сезонов"
    msg_archive.answer = AsyncMock()

    await handle_second_player_input(msg_archive, state)
    state.clear.assert_called_once()
