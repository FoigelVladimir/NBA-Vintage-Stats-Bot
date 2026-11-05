"""End-to-End (E2E) tests for the Teams Hub, rosters, standings, and cross-linking."""
from unittest.mock import AsyncMock, MagicMock
import pytest

from bot.database.models import Team
from bot.database.repositories.team import TeamRepository
from bot.players.handlers import handle_player_nav_callback, set_stats_provider
from bot.teams.handlers import (
    callback_conference_teams,
    callback_main_menu,
    callback_standings,
    callback_team_card,
    callback_team_roster,
    callback_team_stats,
    callback_teams_hub,
    cmd_teams_hub,
    set_team_stats_provider,
)
from bot.players.keyboards import PlayerNavCallback
from bot.teams.keyboards import TeamNavCallback
from bot.services.base_stats_provider import BaseStatsProvider, StatsServiceUnavailableError
from tests.conftest import MockStatsProvider, create_mock_callback, create_mock_message


@pytest.fixture(autouse=True)
def setup_mock_stats_providers():
    """Ensure mock stats provider is active for player and team routers during tests."""
    mock_provider = MockStatsProvider()
    set_stats_provider(mock_provider)
    set_team_stats_provider(mock_provider)
    yield


@pytest.mark.asyncio
async def test_e2e_teams_hub_main_menu():
    """E2E Test: User opens the Teams Hub from message or command."""
    msg = create_mock_message("/teams")
    await cmd_teams_hub(msg)

    assert msg.answer.called
    call_args = msg.answer.call_args
    sent_text = call_args[0][0] if call_args[0] else call_args.kwargs.get("text", "")
    assert "Хаб команд" in sent_text

    # Also test callback hub return
    cb = create_mock_callback(TeamNavCallback(action="hub").pack())
    await callback_teams_hub(cb)
    assert cb.answer.called


@pytest.mark.asyncio
async def test_e2e_teams_hub_conference_selection(test_session_maker):
    """E2E Test: User selects Eastern Conference and sees list of 15 teams."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        cb = create_mock_callback(TeamNavCallback(action="conf", conference="East").pack())
        await callback_conference_teams(cb, TeamNavCallback(action="conf", conference="East"), repo)

        assert cb.answer.called
        assert cb.message.edit_text.called or cb.message.edit_caption.called
        call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
        assert "Восточная конференция" in sent_text


@pytest.mark.asyncio
async def test_e2e_team_card_view(test_session_maker):
    """E2E Test: User clicks on Boston Celtics team card."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        cb = create_mock_callback(TeamNavCallback(action="card", team_id=1610612738, conference="East").pack())
        await callback_team_card(cb, TeamNavCallback(action="card", team_id=1610612738, conference="East"), repo)

        assert cb.answer.called
        call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
        assert "BOSTON CELTICS" in sent_text
        assert "Atlantic Division" in sent_text
        assert "Текущее положение команды пока недоступно" in sent_text
        assert "#1 на Востоке" not in sent_text  # Past-season fixture cannot become current results.
        assert '52-14' not in sent_text and 'W5' not in sent_text


@pytest.mark.asyncio
async def test_e2e_team_roster_view(test_session_maker):
    """E2E Test: User views team roster with player buttons."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        cb = create_mock_callback(TeamNavCallback(action="roster", team_id=1610612738, conference="East").pack())
        await callback_team_roster(cb, TeamNavCallback(action="roster", team_id=1610612738, conference="East"), repo)

        assert cb.answer.called
        call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
        assert "Текущий состав: Boston Celtics" in sent_text
        assert "Всего игроков в заявке" in sent_text


@pytest.mark.asyncio
async def test_e2e_team_roster_to_player_card_cross_linking():
    """E2E Test: Seamless cross-linking from roster to player card and back to roster."""
    # 1. User clicks on Jayson Tatum from roster
    callback_data = PlayerNavCallback(
        player_id=1628369,
        action="card",
        back_to="troster_1610612738_East",
    )
    cb = create_mock_callback(callback_data.pack())
    await handle_player_nav_callback(cb, callback_data)

    assert cb.answer.called
    # Check that the card was rendered and contains Jayson Tatum
    # And check that the reply keyboard has "⬅️ В ростер команды"
    call_mock = cb.message.edit_caption if cb.message.edit_caption.called else cb.message.edit_text
    reply_markup = call_mock.call_args.kwargs.get("reply_markup")
    assert reply_markup is not None

    # Find the back button text and callback data
    all_buttons = [btn for row in reply_markup.inline_keyboard for btn in row]
    back_btn = next((b for b in all_buttons if "В ростер команды" in b.text), None)
    assert back_btn is not None, "Button '⬅️ В ростер команды' must be present when back_to is set!"
    assert "team" in back_btn.callback_data


@pytest.mark.asyncio
async def test_e2e_western_conference_to_lal_flow(test_session_maker):
    """E2E Test: Flow: Main Menu -> Teams Hub -> West -> 15 Clubs Grid -> LAL Card."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        lakers = Team(
            id=1610612747, full_name="Los Angeles Lakers", abbreviation="LAL",
            conference="West", division="Pacific"
        )
        session.add(lakers)
        await session.commit()

        # Step 1: Select Western Conference
        cb_west = create_mock_callback(TeamNavCallback(action="conf", conference="West").pack())
        await callback_conference_teams(cb_west, TeamNavCallback(action="conf", conference="West"), repo)
        call_mock_west = cb_west.message.edit_text if cb_west.message.edit_text.called else cb_west.message.edit_caption
        sent_west_text = call_mock_west.call_args.kwargs.get("text") or call_mock_west.call_args.kwargs.get("caption") or ""
        assert "Западная конференция" in sent_west_text

        # Step 2: Open LAL Team Card
        cb_lal = create_mock_callback(TeamNavCallback(action="card", team_id=1610612747, conference="West").pack())
        await callback_team_card(cb_lal, TeamNavCallback(action="card", team_id=1610612747, conference="West"), repo)
        call_mock_lal = cb_lal.message.edit_text if cb_lal.message.edit_text.called else cb_lal.message.edit_caption
        sent_lal_text = call_mock_lal.call_args.kwargs.get("text") or call_mock_lal.call_args.kwargs.get("caption") or ""
        assert "LOS ANGELES LAKERS" in sent_lal_text
        assert "Pacific Division" in sent_lal_text
        assert "Текущее положение команды пока недоступно" in sent_lal_text
        assert "40-26" not in sent_lal_text and "#3 на Западе" not in sent_lal_text


@pytest.mark.asyncio
async def test_e2e_team_roster_pagination(test_session_maker):
    """E2E Test: Team card -> View Roster -> Navigate Page 2."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        # View Roster Page 2
        cb = create_mock_callback(TeamNavCallback(action="roster", team_id=1610612738, conference="East", page=2).pack())
        await callback_team_roster(cb, TeamNavCallback(action="roster", team_id=1610612738, conference="East", page=2), repo)

        assert cb.answer.called
        call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
        assert "Текущий состав: Boston Celtics" in sent_text


@pytest.mark.asyncio
async def test_e2e_team_advanced_stats_view(test_session_maker):
    """E2E Test: User views team advanced statistics screen."""
    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        cb = create_mock_callback(TeamNavCallback(action="stats", team_id=1610612738, conference="East").pack())
        await callback_team_stats(cb, TeamNavCallback(action="stats", team_id=1610612738, conference="East"), repo)

        assert cb.answer.called
        call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
        sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
        assert "Статистика команды: Boston Celtics" in sent_text
        assert "Pace" in sent_text
        assert "ORTG" in sent_text
        assert "DRTG" in sent_text
        assert "Net Rating" in sent_text


@pytest.mark.asyncio
async def test_e2e_league_standings_view():
    """E2E Test: User views standings table for East and switches to West."""
    cb = create_mock_callback(TeamNavCallback(action="standings", conference="East").pack())
    await callback_standings(cb, TeamNavCallback(action="standings", conference="East"))

    assert cb.answer.called
    call_mock = cb.message.edit_text if cb.message.edit_text.called else cb.message.edit_caption
    sent_text = call_mock.call_args.kwargs.get("text") or call_mock.call_args.kwargs.get("caption") or ""
    assert "Турнирная таблица NBA (Восточная конференция)" in sent_text
    assert "BOS" in sent_text
    assert "52-14" in sent_text

    # Switch to West
    cb_west = create_mock_callback(TeamNavCallback(action="standings", conference="West").pack())
    await callback_standings(cb_west, TeamNavCallback(action="standings", conference="West"))
    call_mock_west = cb_west.message.edit_text if cb_west.message.edit_text.called else cb_west.message.edit_caption
    sent_text_west = call_mock_west.call_args.kwargs.get("text") or call_mock_west.call_args.kwargs.get("caption") or ""
    assert "Турнирная таблица NBA (Западная конференция)" in sent_text_west
    assert "OKC" in sent_text_west


@pytest.mark.asyncio
async def test_e2e_team_hub_graceful_degradation(test_session_maker):
    """E2E Test: Graceful degradation when external statistics service fails."""
    class FailingStatsProvider(BaseStatsProvider):
        async def get_player_bio(self, player_id: int):
            raise StatsServiceUnavailableError()
        async def get_current_season_stats(self, player_id: int):
            raise StatsServiceUnavailableError()
        async def get_career_stats(self, player_id: int):
            raise StatsServiceUnavailableError()
        async def get_seasons_list(self, player_id: int):
            raise StatsServiceUnavailableError()
        async def get_season_detail(self, player_id: int, season_id: str):
            raise StatsServiceUnavailableError()
        async def get_game_log(self, player_id: int, limit: int = 5, *args, **kwargs):
            raise StatsServiceUnavailableError()
        async def get_advanced_stats(self, player_id: int):
            raise StatsServiceUnavailableError()
        async def get_team_roster(self, team_id: int):
            raise StatsServiceUnavailableError()
        async def get_standings(self, season=None):
            raise StatsServiceUnavailableError()
        async def get_playoffs_summary(self, season: str):
            raise StatsServiceUnavailableError()
        async def get_team_stats(self, team_id: int):
            raise StatsServiceUnavailableError()
        async def get_historical_all_nba(self, season: str):
            raise StatsServiceUnavailableError()
        async def get_all_star_game_summary(self, season: str):
            raise StatsServiceUnavailableError()
        async def get_scoreboard(self, game_date=None):
            raise StatsServiceUnavailableError()
        async def get_game_box_score(self, game_id: str):
            raise StatsServiceUnavailableError()
        async def get_league_team_ratings(self, season=None):
            raise StatsServiceUnavailableError()

    set_team_stats_provider(FailingStatsProvider())

    async with test_session_maker() as session:
        repo = TeamRepository(session)
        celtics = Team(
            id=1610612738, full_name="Boston Celtics", abbreviation="BOS",
            conference="East", division="Atlantic"
        )
        session.add(celtics)
        await session.commit()

        # Roster with failed service
        cb = create_mock_callback(TeamNavCallback(action="roster", team_id=1610612738).pack())
        await callback_team_roster(cb, TeamNavCallback(action="roster", team_id=1610612738), repo)
        assert cb.message.edit_text.called
        result = cb.message.edit_text.call_args.kwargs
        assert "Не удалось загрузить данные" in result["text"]
        assert result["reply_markup"].inline_keyboard[0][0].text == "🔄 Повторить"

        # Standings with failed service
        cb_st = create_mock_callback(TeamNavCallback(action="standings").pack())
        await callback_standings(cb_st, TeamNavCallback(action="standings"))
        assert cb_st.message.edit_text.called
        assert "Не удалось загрузить данные" in cb_st.message.edit_text.call_args.kwargs["text"]
