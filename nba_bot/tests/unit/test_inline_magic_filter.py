import asyncio
from contextvars import ContextVar
import threading
from types import SimpleNamespace

import pytest
from aiogram import Bot, Dispatcher, F, Router
from aiogram.dispatcher.event.handler import FilterObject
from aiogram.types import CallbackQuery, Message

from bot.filters import InlineMagicFilter
from tests.load.scenarios import Action, make_update
from tests.load.transport import OfflineTelegramSession


@pytest.mark.asyncio
@pytest.mark.parametrize("rule", [
    F.text, F.text == "Команды", F.text.in_({"Команды", "Архив"}),
    F.text.startswith("⭐"), F.data.startswith("player_"),
    F.data.in_(["nav:main_menu", "main_menu"]), F.text.as_("query"),
    ~F.text, (F.text == "Команды") | (F.data == "player_2544"),
])
async def test_same_magic_results_for_missing_empty_and_present_fields(rule):
    filter_ = InlineMagicFilter(rule)
    for event in (SimpleNamespace(text="Команды", data="player_2544"),
                  SimpleNamespace(text="⭐ Мой клуб", data="nav:main_menu"),
                  SimpleNamespace(text=None, data=None), SimpleNamespace(text="", data=""),
                  SimpleNamespace()):
        expected = rule.resolve(event)
        actual = await filter_(event)
        assert actual == expected and type(actual) is type(expected)


@pytest.mark.asyncio
async def test_filterobject_is_async_and_never_submits_tiny_rule_to_workers(monkeypatch):
    marker = ContextVar("marker", default="missing")
    token = marker.set("current")
    caller_thread = threading.get_ident()

    class Rule:
        def resolve(self, value):
            assert threading.get_ident() == caller_thread and marker.get() == "current"
            return {"query": value.text}

    async def forbidden(*args, **kwargs):
        raise AssertionError("pure inline predicates must not enter the thread queue")

    monkeypatch.setattr(asyncio, "to_thread", forbidden)
    try:
        object_ = FilterObject(InlineMagicFilter(Rule()))
        assert object_.awaitable
        assert await object_.call(SimpleNamespace(text="A")) == {"query": "A"}
    finally:
        marker.reset(token)


@pytest.mark.asyncio
async def test_dispatcher_route_order_alias_injection_and_legacy_callbacks(monkeypatch):
    dispatcher, router = Dispatcher(), Router()
    seen = []

    async def forbidden(*args, **kwargs):
        raise AssertionError("unexpected filter worker")

    monkeypatch.setattr(asyncio, "to_thread", forbidden)

    @router.message(InlineMagicFilter(F.text == "Команды"))
    async def exact(message: Message):
        seen.append("exact")

    @router.message(InlineMagicFilter(F.text.as_("query")))
    async def fallback(message: Message, query: str):
        seen.append(query)

    @router.callback_query(InlineMagicFilter(F.data.startswith("player_")))
    async def legacy(callback: CallbackQuery):
        seen.append(callback.data)

    dispatcher.include_router(router)
    bot = Bot("123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV", session=OfflineTelegramSession())
    try:
        for number, (callback, payload) in enumerate([(False, "Команды"), (False, "Curry"),
                                                    (True, "player_2544"), (True, "invalid")]):
            update = make_update(Action("unit", callback, payload), 10, number, bot=bot)
            await dispatcher.feed_update(bot, update)
        assert seen == ["exact", "Curry", "player_2544"]
    finally:
        await bot.session.close()
