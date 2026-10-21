"""Production incident and audit regressions; no real Telegram or NBA traffic."""

import asyncio
import json
import os
import re
from datetime import datetime, timedelta, timezone
from html import escape, unescape
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, SendMessage
from aiogram.types import Chat, InaccessibleMessage
from bot.services.process_identity import process_identity
from scripts.check_runtime_health import check


@pytest.mark.parametrize(
    "case", ["alive", "dead", "reused", "missing", "expected_mismatch", "stale"]
)
def test_health_requires_current_process_birth(tmp_path, case):
    pid = os.getpid()
    state = dict(
        pid=pid,
        process_identity=process_identity(pid),
        heartbeat=datetime.now(timezone.utc).isoformat(),
        writer_running=True,
        worker_running=True,
        free_bytes=10 * 1024**3,
        refresh_health="ready",
        polling={"ready": True},
    )
    if case == "dead":
        state["pid"] = 99999999
    if case == "reused":
        state["process_identity"] = "prior-process-birth"
    if case == "missing":
        state.pop("process_identity")
    if case == "stale":
        state["heartbeat"] = (
            datetime.now(timezone.utc) - timedelta(minutes=5)
        ).isoformat()
    path = tmp_path / "health.json"
    path.write_text(json.dumps(state))
    expected = pid + 1 if case == "expected_mismatch" else pid
    assert check(path, require_refresh=True, expected_pid=expected)[0] == (
        case == "alive"
    )


def test_health_rejects_failed_or_missing_polling(tmp_path):
    state = dict(
        pid=os.getpid(),
        process_identity=process_identity(os.getpid()),
        heartbeat=datetime.now(timezone.utc).isoformat(),
        writer_running=True,
        worker_running=True,
        free_bytes=10 * 1024**3,
    )
    path = tmp_path / "health.json"
    for polling in ({}, {"ready": False}):
        state["polling"] = polling
        path.write_text(json.dumps(state))
        assert not check(path)[0]


@pytest.mark.asyncio
async def test_polling_conflict_is_reported_and_success_recovers(monkeypatch):
    from aiogram.exceptions import TelegramConflictError
    from aiogram.methods import GetUpdates
    from bot.middlewares import data_status
    from bot.services.telegram_health import PollingHealth

    health = PollingHealth()
    monkeypatch.setattr(data_status, "polling_health", health)
    method = GetUpdates()
    request = AsyncMock(return_value=[])
    assert not health.snapshot()["ready"]
    await data_status.DataStatusMiddleware()(request, None, method)
    assert health.snapshot()["ready"]
    request.side_effect = TelegramConflictError(method=method, message="conflict")
    with pytest.raises(TelegramConflictError):
        await data_status.DataStatusMiddleware()(request, None, method)
    assert health.snapshot()["ready"] is False
    assert health.snapshot()["last_error"] == "TelegramConflictError"
    request.side_effect = None
    await data_status.DataStatusMiddleware()(request, None, method)
    assert health.snapshot()["ready"]
    assert not health.snapshot(now=datetime.now(timezone.utc) + timedelta(seconds=181))[
        "ready"
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("found", [False, True])
@pytest.mark.parametrize("query", ["<b>&", "x" * 4096, "😀&" * 2048])
async def test_search_escapes_and_bounds_echo(monkeypatch, found, query):
    from bot.handlers import common

    monkeypatch.setattr(common, "get_players_inline_keyboard", lambda items: None)
    message = SimpleNamespace(text=query, answer=AsyncMock())
    services = SimpleNamespace(
        search=SimpleNamespace(players=[1], search=lambda *a, **k: [1] if found else [])
    )
    await common.handle_player_search_message(message, services=services)
    text = message.answer.call_args.args[0]
    assert escape(query[:200] + ("…" if len(query) > 200 else "")) in text
    plain = unescape(re.sub(r"</?b>", "", text))
    assert len(plain.encode("utf-16-le")) // 2 < 4096


@pytest.mark.asyncio
async def test_inaccessible_screen_is_acknowledged_once_without_edit():
    from bot.handlers.screen_request import screen_request

    callback = SimpleNamespace(
        message=InaccessibleMessage(
            chat=Chat(id=1, type="private"), message_id=1, date=0
        ),
        answer=AsyncMock(),
    )
    handler = AsyncMock()
    await screen_request(handler)(callback)
    handler.assert_not_awaited()
    callback.answer.assert_awaited_once()
    assert "/start" in callback.answer.call_args.args[0]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method,description,ignored",
    [
        (
            AnswerCallbackQuery(callback_query_id="synthetic"),
            "query is too old and response timeout expired or query ID is invalid",
            True,
        ),
        (
            AnswerCallbackQuery(callback_query_id="synthetic"),
            "Bad Request: unrelated problem",
            False,
        ),
        (SendMessage(chat_id=1, text="hello"), "query is too old", False),
    ],
)
async def test_expired_callback_does_not_mask_other_api_errors(
    method, description, ignored
):
    from bot.middlewares.data_status import DataStatusMiddleware

    request = AsyncMock(
        side_effect=TelegramBadRequest(method=method, message=description)
    )
    if ignored:
        assert await DataStatusMiddleware()(request, None, method) is True
    else:
        with pytest.raises(TelegramBadRequest):
            await DataStatusMiddleware()(request, None, method)
    request.assert_awaited_once()


@pytest.mark.asyncio
async def test_scoreboard_ack_precedes_slow_read():
    from bot.handlers.scoreboard import callback_scoreboard_nav
    from bot.keyboards.scoreboard import ScoreboardNavCallback
    from bot.schemas.scoreboard import ScoreboardDTO

    callback = SimpleNamespace(
        answer=AsyncMock(), message=SimpleNamespace(photo=None, edit_text=AsyncMock())
    )

    async def read(day):
        callback.answer.assert_awaited_once()
        return ScoreboardDTO(date_str=day)

    services = SimpleNamespace(matches=SimpleNamespace(get_scoreboard=read))
    await callback_scoreboard_nav(
        callback,
        ScoreboardNavCallback(action="date", date_str="2026-10-20"),
        services=services,
    )
    callback.answer.assert_awaited_once()
    callback.message.edit_text.assert_awaited_once()


@pytest.mark.asyncio
async def test_saturated_pending_reads_preserve_copy_and_evidence():
    from contextvars import ContextVar

    from bot.domain.pending_reads import PendingReads

    evidence = ContextVar("test_evidence", default=())
    reads = PendingReads(evidence=evidence)
    release = asyncio.Event()

    async def hold():
        await release.wait()

    tasks = [asyncio.create_task(reads.run(i, hold)) for i in range(512)]
    await asyncio.sleep(0)
    cached = {"items": []}

    async def operation():
        evidence.set(evidence.get() + ("observed",))
        return cached

    try:
        first = await reads.run("overflow", operation)
        first["items"].append(1)
        assert cached == {"items": []}
        assert evidence.get() == ("observed",)
        assert len(reads.pending) == 512
    finally:
        release.set()
        await asyncio.gather(*tasks)


@pytest.mark.asyncio
@pytest.mark.parametrize("remaining", [4, -4])
async def test_idle_scheduler_wakes_for_empty_board_expiry(monkeypatch, remaining):
    from bot.schemas.scoreboard import ScoreboardDTO
    from bot.services import durable_live_scheduler as module
    from bot.services.live_daemon import LiveDaemon, LiveFSMState

    now = datetime(2026, 10, 20, 12, tzinfo=timezone.utc)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

    monkeypatch.setattr(module, "datetime", Clock)

    async def board(day, **kw):
        return ScoreboardDTO(
            date_str=day,
            fresh_until=now + timedelta(seconds=remaining),
            is_stale=remaining < 0,
        )

    local = SimpleNamespace(get_scoreboard=board, refresh=AsyncMock())
    daemon = object.__new__(LiveDaemon)
    daemon.active_watched_games = {}
    daemon.state = LiveFSMState.IDLE
    scheduler = module.DurableLiveScheduler(local, daemon)
    scheduler.postgame = SimpleNamespace(catch_up=AsyncMock())
    scheduler.coverage = SimpleNamespace(tick=AsyncMock())
    await scheduler.tick()
    assert scheduler.next_delay == (4 if remaining > 0 else 60)
    assert local.refresh.await_count == (0 if remaining > 0 else 2)
    for call in local.refresh.call_args_list:
        assert call.kwargs["respect_retry_at"] is True
