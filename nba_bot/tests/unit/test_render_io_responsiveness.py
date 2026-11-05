import asyncio
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest


@pytest.mark.asyncio
@pytest.mark.parametrize("screen", ["archive", "comparison", "team", "favorite_team"])
async def test_archive_io_does_not_block_other_screens(screen, monkeypatch):
    """An unrelated coroutine runs while the screen waits on synchronous archive I/O."""
    loop = asyncio.get_running_loop()
    event_loop_thread = threading.get_ident()
    entered = asyncio.Event()
    release = threading.Event()
    calls = []

    def blocking_read():
        calls.append(threading.get_ident())
        assert threading.get_ident() != event_loop_thread
        loop.call_soon_threadsafe(entered.set)
        assert release.wait(5), "The event loop could not release the archive read"

    message = SimpleNamespace(photo=[], edit_text=AsyncMock(), answer=AsyncMock(),
                              chat=SimpleNamespace(id=910071), message_id=10)
    if screen == "archive":
        import bot.archive.handlers as archive
        from bot.archive.keyboards import ArchiveNavCallback

        def team_id(name):
            blocking_read()
            return 1

        def render(**kwargs):
            blocking_read()
            return "rendered archive"

        monkeypatch.setattr(archive.FranchiseLineageRegistry, "get_team_id_by_name", team_id)
        monkeypatch.setattr(archive, "format_season_card_text", render)
        monkeypatch.setattr(archive, "get_season_card_kb", lambda **kwargs: None)
        season = SimpleNamespace(
            season_id="2015-16", decade="2010s", champion_team_id=None,
            champion_name="Champion", runner_up_name="Runner", finals_score="4-3",
            finals_mvp=None, season_mvp=None, scoring_leader=None,
        )
        callback = SimpleNamespace(answer=AsyncMock(), message=message)
        action = archive.callback_archive_season_card(
            callback, ArchiveNavCallback(action="season", season_id=season.season_id),
            SimpleNamespace(get_season=AsyncMock(return_value=season)),
        )
        expected = "rendered archive"
        output = message.edit_text
    elif screen == "comparison":
        import bot.comparison.handlers as compare
        from bot.schemas.compare import HeadToHeadCompareDTO, PlayerCompareItemDTO

        def render(payload):
            blocking_read()
            return "rendered comparison"

        monkeypatch.setattr(compare, "format_head_to_head_screen", render)
        monkeypatch.setattr(compare, "get_compare_screen_kb", lambda **kwargs: None)
        payload = HeadToHeadCompareDTO(
            player_1=PlayerCompareItemDTO(player_id=1, player_name="First"),
            player_2=PlayerCompareItemDTO(player_id=2, player_name="Second"),
        )
        services = SimpleNamespace(analytics=SimpleNamespace(
            build_compare_payload=AsyncMock(return_value=payload)))
        action = compare.render_and_send_comparison(message, 1, 2, services=services)
        expected = "rendered comparison"
        output = message.answer
    else:
        import bot.teams.handlers as team
        from bot.teams.keyboards import TeamNavCallback
        from bot.services import finance

        def render(**kwargs):
            blocking_read()
            return "rendered team"

        monkeypatch.setattr(team, "format_team_card_text", render)
        monkeypatch.setattr(team, "build_zero_payload_preview", lambda *args, **kwargs: ("", None))
        monkeypatch.setattr(team, "get_team_card_kb", lambda **kwargs: None)
        monkeypatch.setattr(finance, "team_finance_card_block", AsyncMock(return_value=""))
        saved_team = SimpleNamespace(id=1, full_name="Known", abbreviation="KNW", conference="East", division="Atlantic")
        repository = SimpleNamespace(get_by_id=AsyncMock(return_value=saved_team))
        services = SimpleNamespace(teams=SimpleNamespace(
            get_team_metadata=AsyncMock(return_value=saved_team),
            get_standings=AsyncMock(return_value=None),
        ))
        if screen == "team":
            output = AsyncMock()
            monkeypatch.setattr(team, "safe_edit_content", output)
            callback = SimpleNamespace(answer=AsyncMock(), message=message)
            action = team.callback_team_card.__wrapped__(
                callback, TeamNavCallback(action="card", team_id=1), repository, services=services,
            )
        else:
            message.from_user = SimpleNamespace(id=9)
            preferences = SimpleNamespace(get_user_preference=AsyncMock(
                return_value=SimpleNamespace(favorite_team_id=1)))
            action = team.cmd_my_favorite_team(message, repository, preferences, services=services)
            output = message.answer
        expected = "rendered team"

    task = asyncio.create_task(action)
    try:
        await asyncio.wait_for(entered.wait(), timeout=2)
        # This coroutine can run before the synchronous read completes.
        assert not task.done()
    finally:
        release.set()
    await asyncio.wait_for(task, timeout=10)
    output.assert_awaited_once()
    assert output.call_args.kwargs.get("text", output.call_args.args[0] if output.call_args.args else None) == expected
    assert len(calls) == (3 if screen == "archive" else 1)
