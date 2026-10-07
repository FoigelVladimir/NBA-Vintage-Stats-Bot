"""Shared message/callback admission before database sessions, without waiting queues."""
from collections import deque
from dataclasses import dataclass, field
import time
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery
from bot.security.admission import RequestAdmission, WindowBudget, request_admission


@dataclass
class _UserWindow:
    timestamps: deque = field(default_factory=deque)
    active: int = 0
    last_notice: float = float('-inf')
    last_seen: float = 0.0


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self, max_clicks=3, window_seconds=1.0, *, per_minute=30,
                 per_user_concurrency=2, global_concurrency=32, notification_seconds=10.0,
                 jobs_per_minute=10, max_keys=10000, clock=time.monotonic):
        super().__init__()
        if min(max_clicks, window_seconds, per_minute, per_user_concurrency,
               global_concurrency, notification_seconds, max_keys) <= 0:
            raise ValueError('positive admission settings required')
        self.max_clicks, self.window_seconds = max_clicks, window_seconds
        self.per_minute = per_minute
        self.per_user_concurrency, self.global_concurrency = per_user_concurrency, global_concurrency
        self.notification_seconds, self.max_keys, self.clock = notification_seconds, max_keys, clock
        self.windows = {}
        self.active = 0
        self.last_cleanup = clock()
        self.job_budget = WindowBudget(jobs_per_minute, clock=clock, max_keys=max_keys)

    @staticmethod
    def principal(event):
        user = getattr(event, 'from_user', None)
        if user is not None:
            return ('user', user.id)
        message = event.message if isinstance(event, CallbackQuery) else event
        chat = getattr(message, 'chat', None)
        return ('chat', chat.id) if chat is not None else None

    async def __call__(self, handler, event, data):
        key = self.principal(event)
        if key is None:
            return None
        now = self.clock()
        horizon = max(60.0, self.window_seconds, self.notification_seconds)
        if now - self.last_cleanup >= horizon or len(self.windows) >= self.max_keys:
            self.windows = {k: w for k, w in self.windows.items()
                            if w.active or w.last_seen > now - horizon}
            self.last_cleanup = now
        window = self.windows.get(key)
        if window is None:
            # Do not evict a live window: doing so would reset someone else's quota.
            if len(self.windows) >= self.max_keys:
                return None
            window = self.windows[key] = _UserWindow()
        window.last_seen = now
        while window.timestamps and window.timestamps[0] <= now - max(60.0, self.window_seconds):
            window.timestamps.popleft()
        denied = (sum(t > now - self.window_seconds for t in window.timestamps) >= self.max_clicks
                  or sum(t > now - 60 for t in window.timestamps) >= self.per_minute
                  or window.active >= self.per_user_concurrency
                  or self.active >= self.global_concurrency)
        if denied:
            if now - window.last_notice >= self.notification_seconds:
                window.last_notice = now
                try:
                    if isinstance(event, CallbackQuery):
                        await event.answer('⏳ Не так быстро!', show_alert=False)
                    else:
                        await event.answer('⏳ Слишком много запросов. Повторите чуть позже.')
                except Exception:
                    pass
            return None
        window.timestamps.append(now)
        window.active += 1
        self.active += 1
        token = request_admission.set(RequestAdmission(key, self.job_budget))
        try:
            return await handler(event, data)
        finally:
            request_admission.reset(token)
            window.active -= 1
            self.active -= 1
