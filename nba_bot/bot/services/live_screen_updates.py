"""Bounded subscriptions for open live screens, independent of source transport."""
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging
import time
from typing import Any
from weakref import WeakValueDictionary

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from bot.services.screen_data_status import append_data_status, screen_reads

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LiveView:
    kind: str
    game_date: str
    game_id: str = ""
    side: str = "home"
    page: int = 1


@dataclass(frozen=True)
class RenderedLiveView:
    text: str
    reply_markup: Any
    live: bool


@dataclass
class Subscription:
    view: LiveView
    expires_at: float
    caption: bool
    last_text: str | None = None


class LiveScreenUpdates:
    def __init__(self, *, ttl_seconds: float = 180, capacity: int = 1000,
                 clock: Callable[[], float] = time.monotonic) -> None:
        if ttl_seconds <= 0 or capacity < 1:
            raise ValueError("positive subscription limits required")
        self.ttl_seconds, self.capacity, self.clock = ttl_seconds, capacity, clock
        self.subscriptions: dict[tuple[int, int], Subscription] = {}
        self._renderer: Callable[[LiveView], Awaitable[RenderedLiveView]] | None = None
        self._bot = None
        self._task: asyncio.Task | None = None
        self._paused_until = 0.0
        # Callers retain their lease through async-with or tick's local `lock`.
        # Idle messages must not fill a permanent registry and force unrelated
        # users through one overflow lock after enough navigation history.
        self._locks: WeakValueDictionary[tuple[int, int], asyncio.Lock] = WeakValueDictionary()

    def message_lock(self, chat_id: int, message_id: int) -> asyncio.Lock:
        key = (chat_id, message_id)
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    def register(self, chat_id: int, message_id: int, view: LiveView, *, caption=False) -> None:
        key = (chat_id, message_id)
        if key not in self.subscriptions and len(self.subscriptions) >= self.capacity:
            oldest = min(self.subscriptions, key=lambda k: self.subscriptions[k].expires_at)
            self.subscriptions.pop(oldest)
        self.subscriptions[key] = Subscription(view, self.clock() + self.ttl_seconds, caption)

    def cancel(self, chat_id: int, message_id: int) -> None:
        self.subscriptions.pop((chat_id, message_id), None)

    async def tick(self) -> None:
        now = self.clock()
        for key, subscription in list(self.subscriptions.items()):
            if subscription.expires_at <= now:
                self.subscriptions.pop(key, None)
        if now < self._paused_until or self._renderer is None or self._bot is None:
            return
        # One read/render per view in a tick, shared by all its subscribers.
        views: dict[tuple[LiveView, bool], RenderedLiveView] = {}
        edits = 0
        for key, subscription in list(self.subscriptions.items()):
            lock = self.message_lock(*key)
            await lock.acquire()
            token = screen_reads.set(())
            try:
                if self.subscriptions.get(key) is not subscription:
                    continue
                view_key = (subscription.view, subscription.caption)
                if view_key not in views:
                    rendered = await self._renderer(subscription.view)
                    views[view_key] = RenderedLiveView(
                        append_data_status(rendered.text, 1024 if subscription.caption else 4096),
                        rendered.reply_markup, rendered.live)
                rendered = views[view_key]
                if self.subscriptions.get(key) is not subscription:
                    continue  # A navigation event replaced this view during the read.
                if rendered.text != subscription.last_text:
                    screen_reads.set(())  # Footer already included; middleware must not append it twice.
                    method = self._bot.edit_message_caption if subscription.caption else self._bot.edit_message_text
                    content = {"caption" if subscription.caption else "text": rendered.text}
                    await method(chat_id=key[0], message_id=key[1], reply_markup=rendered.reply_markup, **content)
                    subscription.last_text = rendered.text
                    edits += 1
                    self.subscriptions.pop(key, None)
                    self.subscriptions[key] = subscription
                if not rendered.live:
                    self.subscriptions.pop(key, None)
            except TelegramRetryAfter as exc:
                self._paused_until = self.clock() + exc.retry_after
                break
            except TelegramBadRequest as exc:
                if "message is not modified" in str(exc).lower():
                    subscription.last_text = rendered.text
                else:
                    self.subscriptions.pop(key, None)
            except TelegramForbiddenError:
                self.subscriptions.pop(key, None)
            except Exception as exc:
                logger.warning("Live screen refresh failed: %s", type(exc).__name__)
            finally:
                screen_reads.reset(token)
                lock.release()
            if edits >= 20:
                # Rotate served subscriptions so the next tick can serve other messages.
                current = self.subscriptions.pop(key, None)
                if current is not None:
                    self.subscriptions[key] = current
                break

    def configure(self, bot, renderer: Callable[[LiveView], Awaitable[RenderedLiveView]]) -> None:
        self._bot, self._renderer = bot, renderer

    def start(self, bot, renderer: Callable[[LiveView], Awaitable[RenderedLiveView]]) -> None:
        self.configure(bot, renderer)
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def _run(self) -> None:
        from bot.services.live_policy import configured_live_policy
        while True:
            await asyncio.sleep(min(configured_live_policy().scoreboard_seconds,
                                    configured_live_policy().boxscore_seconds))
            await self.tick()

    async def shutdown(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        self.subscriptions.clear()
        self._locks.clear()


live_screen_updates = LiveScreenUpdates()
