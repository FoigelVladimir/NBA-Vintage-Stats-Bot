"""Safety and accounting regressions for the process-isolated load stand."""
import importlib.util
import asyncio
import random
import socket
import sqlite3
from pathlib import Path

import pytest
from tests.load.safety import install_firewall, is_loopback
from tests.load.scenarios import flows, make_update


def runner_module():
    spec = importlib.util.spec_from_file_location("load_runner", Path(__file__).resolve().parents[3] / "scripts/run_load_test.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_firewall_blocks_dns_connect_and_connect_ex(monkeypatch):
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, getattr(socket.socket, name))
    monkeypatch.setattr(socket, "getaddrinfo", socket.getaddrinfo)
    install_firewall()
    with socket.socket() as sock:
        for method in (sock.connect, sock.connect_ex):
            with pytest.raises(PermissionError):
                method(("8.8.8.8", 443))
    with pytest.raises(PermissionError):
        socket.getaddrinfo("api.telegram.org", 443)
    assert is_loopback("127.0.0.1") and is_loopback("::1")
    assert not is_loopback("192.168.0.1")


def test_load_environment_does_not_inherit_credentials_or_proxy(monkeypatch, tmp_path):
    monkeypatch.setenv("BOT_TOKEN", "secret")
    monkeypatch.setenv("HTTP_PROXY", "secret")
    monkeypatch.setenv("PYTHONPATH", "secret")
    env = runner_module().isolated_environment(tmp_path / "database.sqlite", tmp_path)
    assert "PLACEHOLDER" in env["BOT_TOKEN"]
    assert "HTTP_PROXY" not in env and "PYTHONPATH" not in env
    assert "secret" not in str(env)
    assert env["DATABASE_URL"].endswith("database.sqlite")


def test_backup_rejects_overwrite_and_preserves_source(tmp_path):
    runner = runner_module()
    source, copy = tmp_path / "source.sqlite", tmp_path / "test.sqlite"
    sql = sqlite3.connect(source)
    sql.execute("CREATE TABLE proof (value INTEGER)")
    sql.execute("INSERT INTO proof VALUES (7)")
    sql.commit()
    sql.close()
    before = runner.digest(source)
    runner.backup(source, copy)
    # SQLite backup may change the destination's internal header counters.
    # Assert preserved logical data, and byte-identical *source*, separately.
    assert before == runner.digest(source)
    restored = sqlite3.connect(copy)
    try:
        assert restored.execute("SELECT value FROM proof").fetchall() == [(7,)]
        assert restored.execute("PRAGMA quick_check").fetchone() == ("ok",)
    finally:
        restored.close()
    with pytest.raises(PermissionError):
        runner.backup(source, source)
    with pytest.raises(PermissionError):
        runner.backup(source, copy)


def test_scenarios_cover_seven_groups_with_valid_callbacks():
    groups = set()
    rng = random.Random(42)
    for number in range(200):
        for action in flows(rng, "2026-10-12", "0012600001"):
            groups.add(action.group)
            update = make_update(action, 900000000+number, number+1)
            if action.callback:
                assert len(update.callback_query.data.encode()) <= 64
    assert len(groups) == 7


def test_search_expectation_matches_actual_player_keyboard():
    from bot.keyboards import get_players_inline_keyboard

    rng = random.Random(42)
    for _ in range(100):
        for action in flows(rng, "2026-10-12", "0012600001"):
            if action.group == "search_card" and not action.callback:
                player_id = 2544 if action.payload == "Леброн" else 201939
                keyboard = get_players_inline_keyboard([
                    {"id": player_id, "full_name": "LeBron James" if player_id == 2544 else "Stephen Curry", "is_active": True}])
                assert action.expected in [button.callback_data for row in keyboard.inline_keyboard for button in row]


def test_quantiles_include_slow_tail():
    runner = runner_module()
    values = [1]*94 + [3]*5 + [10]
    assert runner.quantile(values, .95) == 3
    assert runner.quantile(values, .99) == 3
    assert runner.quantile(values, 1) == 10
    assert runner.quantile([], .95) is None


@pytest.mark.asyncio
async def test_rpc_rejects_reply_to_another_action():
    class Reader:
        async def readline(self):
            return b'{"request_id": 12, "ok": true}\n'

    class Writer:
        def write(self, value):
            assert b'"request_id": 11' in value

        async def drain(self):
            pass

    with pytest.raises(RuntimeError, match="does not match"):
        await runner_module().rpc(Reader(), Writer(), {"type": "action", "request_id": 11})


@pytest.mark.asyncio
async def test_diagnostic_preconnect_keeps_distinct_idle_user_channels():
    clients = set()

    async def echo(reader, writer):
        clients.add(writer)
        try:
            while line := await reader.readline():
                writer.write(line)
                await writer.drain()
        finally:
            clients.discard(writer)
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(echo, "127.0.0.1", 0, backlog=2048)
    streams = {}
    try:
        port = server.sockets[0].getsockname()[1]
        streams = await runner_module().diagnostic_streams(port, 1000)
        assert len(streams) == 1000
        assert len({writer.get_extra_info("sockname") for _, writer in streams.values()}) == 1000
        for number in (0, 31, 32, 999):
            reader, writer = streams[number]
            message = f"user:{number}\n".encode()
            writer.write(message)
            await writer.drain()
            assert await asyncio.wait_for(reader.readline(), 5) == message
    finally:
        for _, writer in streams.values():
            writer.close()
        await asyncio.gather(*(writer.wait_closed() for _, writer in streams.values()))
        server.close()
        await server.wait_closed()
        for writer in list(clients):
            writer.close()


@pytest.mark.asyncio
async def test_offline_telegram_captures_search_button_contract():
    from aiogram import Bot
    from aiogram.methods import SendMessage
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    from tests.load.transport import OfflineTelegramSession, responses

    session = OfflineTelegramSession()
    bot = Bot("123456789:AA_LOAD_PLACEHOLDER", session=session)
    captured = []
    token = responses.set(captured)
    try:
        markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="LeBron", callback_data="pnav:2544:card::1:")]])
        result = await session.make_request(bot, SendMessage(chat_id=900000001, text="Search", reply_markup=markup))
        assert result.chat.id == 900000001
        assert captured[0]["buttons"] == ["pnav:2544:card::1:"]
    finally:
        responses.reset(token)
        await bot.session.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("callback", [False, True])
async def test_mounted_update_keeps_nested_bot_and_avoids_dispatcher_remount(monkeypatch, callback):
    from aiogram import Bot, Dispatcher
    from aiogram.types import Update
    from tests.load.scenarios import Action
    from tests.load.transport import OfflineTelegramSession, responses

    bot = Bot("123456789:AA_LOAD_PLACEHOLDER", session=OfflineTelegramSession())
    dispatcher = Dispatcher()
    update = make_update(Action("search_card", callback, "test"), 900000001, 1, bot=bot)
    event = update.callback_query if callback else update.message
    message = event.message if callback else event
    assert update.bot is bot and event.bot is bot and message.bot is bot and message.chat.bot is bot

    async def render(event):
        message = event.message if callback else event
        await message.answer("Mounted response")

    if callback:
        dispatcher.callback_query.register(render)
    else:
        dispatcher.message.register(render)

    def forbidden_remount(*args, **kwargs):
        raise AssertionError("Dispatcher must receive an already validated mounted Update")

    monkeypatch.setattr(Update, "model_validate", forbidden_remount)
    captured = []
    token = responses.set(captured)
    try:
        await dispatcher.feed_update(bot, update)
        assert any(row.get("text") == "Mounted response" for row in captured)
    finally:
        responses.reset(token)
        await dispatcher.storage.close()
        await bot.session.close()
