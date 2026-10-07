"""Deterministic admission tests: shared event budgets and cancellation safety."""
import asyncio
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import CallbackQuery, Message, User
import pytest
from bot.middlewares.throttling import ThrottlingMiddleware
from bot.security.admission import WindowBudget, request_admission


class Clock:
    now = 0.0
    def __call__(self):
        return self.now


def event(uid=1, *, callback=False, chat=1):
    item = MagicMock(spec=CallbackQuery if callback else Message)
    item.from_user = User(id=uid, is_bot=False, first_name='Test') if uid else None
    if callback:
        item.message = MagicMock(chat=MagicMock(id=chat))
    else:
        item.chat = MagicMock(id=chat)
    item.answer = AsyncMock()
    return item


async def test_shared_message_and_button_window_and_notification_cooldown():
    clock = Clock()
    limiter = ThrottlingMiddleware(clock=clock)
    handler = AsyncMock(return_value='OK')
    message, button = event(), event(callback=True)
    for i in range(20):
        await limiter(handler, message if i % 2 == 0 else button, {})
    assert handler.await_count == 3
    assert message.answer.await_count + button.answer.await_count == 1
    assert await limiter(handler, event(2), {}) == 'OK'
    clock.now = 1
    assert await limiter(handler, message, {}) == 'OK'
    assert request_admission.get() is None


async def test_minute_budget_and_exact_window_expiry():
    clock = Clock()
    limiter = ThrottlingMiddleware(clock=clock)
    handler = AsyncMock(return_value=True)
    for second in range(10):
        clock.now = second
        for _ in range(3):
            assert await limiter(handler, event(), {})
    clock.now = 10
    assert await limiter(handler, event(), {}) is None
    clock.now = 60
    assert await limiter(handler, event(), {})


async def test_chat_fallback_has_separate_namespace():
    clock = Clock()
    limiter = ThrottlingMiddleware(clock=clock)
    handler = AsyncMock(return_value=True)
    for _ in range(3):
        assert await limiter(handler, event(None, chat=1), {})
    assert await limiter(handler, event(None, chat=1), {}) is None
    assert await limiter(handler, event(None, chat=2), {})
    assert await limiter(handler, event(1), {})


async def test_user_and_global_concurrency_release_on_cancel_and_error():
    limiter = ThrottlingMiddleware(global_concurrency=3, max_clicks=100, clock=Clock())
    entered = asyncio.Queue()
    release = asyncio.Event()
    async def hold(evt, data):
        assert request_admission.get() is not None
        await entered.put(True)
        await release.wait()
    tasks = []
    for uid in (1, 1):
        tasks.append(asyncio.create_task(limiter(hold, event(uid), {})))
        await entered.get()
    denied = AsyncMock()
    await limiter(denied, event(1), {})
    denied.assert_not_called()
    tasks.append(asyncio.create_task(limiter(hold, event(2), {})))
    await entered.get()
    await limiter(denied, event(3), {})
    denied.assert_not_called()
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    assert limiter.active == 0
    assert all(w.active == 0 for w in limiter.windows.values())
    failing = AsyncMock(side_effect=RuntimeError('test'))
    with pytest.raises(RuntimeError):
        await limiter(failing, event(), {})
    assert limiter.active == 0
    assert await limiter(AsyncMock(return_value=True), event(), {})


async def test_memory_bound_does_not_reset_existing_limits():
    clock = Clock()
    limiter = ThrottlingMiddleware(clock=clock, max_keys=2)
    handler = AsyncMock(return_value=True)
    assert await limiter(handler, event(1), {})
    assert await limiter(handler, event(2), {})
    assert await limiter(handler, event(3), {}) is None
    assert len(limiter.windows) == 2
    clock.now = 61
    assert await limiter(handler, event(3), {})
    assert len(limiter.windows) == 1
    budget = WindowBudget(1, clock=clock, max_keys=2)
    assert budget.take(1) and budget.take(2)
    assert not budget.take(3) and not budget.take(1)
    clock.now += 60
    assert budget.take(3)
    assert len(budget.entries) == 1


async def test_rejected_event_does_not_open_database_session():
    from bot.middlewares.db import DatabaseSessionMiddleware
    factory = MagicMock()
    database = DatabaseSessionMiddleware(factory)
    limiter = ThrottlingMiddleware(clock=Clock())
    for _ in range(3):
        await limiter(AsyncMock(), event(), {})
    async def enter_database(evt, data):
        return await database(AsyncMock(), evt, data)
    await limiter(enter_database, event(), {})
    factory.assert_not_called()
