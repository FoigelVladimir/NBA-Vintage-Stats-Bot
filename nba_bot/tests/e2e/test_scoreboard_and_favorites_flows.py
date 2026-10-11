"""End-to-End (E2E) tests for daily Scoreboard and User Favorites flows."""
from unittest.mock import AsyncMock
import pytest

from bot.database.models import Team
from bot.database.repositories.team import TeamRepository
from bot.database.repositories.user_preference_repository import UserPreferenceRepository
from bot.handlers.scoreboard import (
    callback_scoreboard_game_detail,
    callback_scoreboard_nav,
    callback_scoreboard_team_jump,
    cmd_scoreboard,
    set_scoreboard_stats_provider,
)
from bot.handlers.team import (
    callback_toggle_favorite,
    cmd_my_favorite_team,
    set_team_stats_provider,
)
from bot.keyboards.scoreboard import ScoreboardNavCallback, ScoreboardTeamChoiceCallback
from bot.keyboards.team import TeamNavCallback
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture(autouse=True)
def setup_mock_providers():
    """Ensure mock stats provider is active for scoreboard and team handlers."""
    mock_provider = MockStatsProvider()
    set_scoreboard_stats_provider(mock_provider)
    set_team_stats_provider(mock_provider)
    yield


@pytest.mark.asyncio
async def test_e2e_scoreboard_command_flow():
    """E2E Test: User sends /games and receives monospace scoreboard table."""
    msg = create_mock_message("/games")
    await cmd_scoreboard(msg)

    assert msg.answer.called
    call_args = msg.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    assert "<pre>" in sent_text
    assert "МАТЧИ" in sent_text
    assert "BOS" in sent_text
    assert "LAL" in sent_text


@pytest.mark.asyncio
async def test_e2e_scoreboard_text_button_flow():
    """E2E Test: User clicks '📅 Матчи дня' from reply menu."""
    msg = create_mock_message("📅 Матчи дня")
    await cmd_scoreboard(msg)

    assert msg.answer.called
    call_args = msg.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    assert "<pre>" in sent_text
    assert "24.10" in sent_text or "МАТЧИ" in sent_text


@pytest.mark.asyncio
async def test_e2e_scoreboard_date_navigation():
    """E2E Test: User flips dates on scoreboard."""
    cb = create_mock_callback(ScoreboardNavCallback(action="date", date_str="2026-10-25").pack())
    cb_data = ScoreboardNavCallback(action="date", date_str="2026-10-25")
    await callback_scoreboard_nav(cb, cb_data)

    assert cb.answer.called
    assert cb.message.edit_text.called
    call_args = cb.message.edit_text.call_args
    edited_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    assert "25.10" in edited_text


@pytest.mark.asyncio
async def test_e2e_scoreboard_game_detail_and_team_jump(test_session_maker):
    """E2E Test: Click game -> see detail -> jump directly to team card."""
    async with test_session_maker() as session:
        team_repo = TeamRepository(session)
        user_pref_repo = UserPreferenceRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        # 1. Click game 0022400101
        cb_game = create_mock_callback(
            ScoreboardNavCallback(action="game", date_str="2026-10-24", game_id="0022400101").pack()
        )
        cb_game_data = ScoreboardNavCallback(action="game", date_str="2026-10-24", game_id="0022400101")
        await callback_scoreboard_game_detail(cb_game, cb_game_data)

        assert cb_game.answer.called
        assert cb_game.message.edit_text.called
        args, kwargs = cb_game.message.edit_text.call_args
        detail_text = kwargs.get("text") or (args[0] if args else "")
        assert "Boston Celtics" in detail_text
        assert "Los Angeles Lakers" in detail_text

        # 2. Jump to Boston Celtics card
        cb_jump = create_mock_callback(
            ScoreboardTeamChoiceCallback(team_id=1610612738, date_str="2026-10-24").pack()
        )
        cb_jump_data = ScoreboardTeamChoiceCallback(team_id=1610612738, date_str="2026-10-24")
        await callback_scoreboard_team_jump(cb_jump, cb_jump_data, team_repo, user_pref_repo)

        assert cb_jump.answer.called
        assert cb_jump.message.edit_text.called
        args, kwargs = cb_jump.message.edit_text.call_args
        card_text = kwargs.get("text") or (args[0] if args else "")
        assert "BOSTON CELTICS (BOS)" in card_text


@pytest.mark.asyncio
async def test_e2e_favorite_team_full_lifecycle(test_session_maker, monkeypatch):
    """E2E Test: Favorite a team -> open via '⭐ Мой клуб' -> unfavorite."""
    import bot.database.session as production
    monkeypatch.setattr(production, "get_session", test_session_maker)
    async with test_session_maker() as session:
        team_repo = TeamRepository(session)
        user_pref_repo = UserPreferenceRepository(session)
        UserPreferenceRepository.clear_cache()

        warriors = Team(
            id=1610612744, full_name="Golden State Warriors", abbreviation="GSW",
            conference="West", division="Pacific"
        )
        session.add(warriors)
        await session.commit()

        # 1. User favorites Warriors
        cb_fav = create_mock_callback(
            TeamNavCallback(action="fav_set", team_id=1610612744, conference="West").pack(),
            user_id=777001
        )
        cb_fav_data = TeamNavCallback(action="fav_set", team_id=1610612744, conference="West")
        await callback_toggle_favorite(cb_fav, cb_fav_data, team_repo, user_pref_repo)

        assert cb_fav.answer.called
        pref = await user_pref_repo.get_user_preference(777001)
        assert pref is not None
        assert pref.favorite_team_id == 1610612744

        # 2. User clicks '⭐ Мой клуб (GSW)'
        msg = create_mock_message("⭐ Мой клуб (GSW)", user_id=777001)
        await cmd_my_favorite_team(msg, team_repo, user_pref_repo)

        assert msg.answer.called
        args, kwargs = msg.answer.call_args
        sent_text = kwargs.get("text") or (args[0] if args else "")
        assert "GOLDEN STATE WARRIORS (GSW)" in sent_text

        # 3. User unfavorites Warriors
        cb_unfav = create_mock_callback(
            TeamNavCallback(action="fav_remove", team_id=1610612744, conference="West").pack(),
            user_id=777001
        )
        cb_unfav_data = TeamNavCallback(action="fav_remove", team_id=1610612744, conference="West")
        await callback_toggle_favorite(cb_unfav, cb_unfav_data, team_repo, user_pref_repo)

        pref_after = await user_pref_repo.get_user_preference(777001)
        assert pref_after is not None
        assert pref_after.favorite_team_id is None
