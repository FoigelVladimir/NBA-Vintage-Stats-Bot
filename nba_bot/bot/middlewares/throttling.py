"""In-Memory Throttling Middleware for rate-limiting click-flood on inline keyboards."""
import time
from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject


class ThrottlingMiddleware(BaseMiddleware):
    """In-memory rate-limiter intercepting spam clicks before DB sessions and handlers.

    Limits inline button taps to no more than `max_clicks` per `window_seconds` (e.g. 3 clicks / 1.0s).
    """

    def __init__(self, max_clicks: int = 3, window_seconds: float = 1.0) -> None:
        super().__init__()
        self.max_clicks = max_clicks
        self.window_seconds = window_seconds
        self._user_timestamps: dict[int, list[float]] = {}
        self._last_cleanup: float = time.monotonic()

    def _cleanup_stale(self, now: float) -> None:
        """Periodic cleanup to prevent unbounded memory growth."""
        if now - self._last_cleanup < 60.0:
            return
        self._last_cleanup = now
        stale_cutoff = now - self.window_seconds
        users_to_del = []
        for uid, ts_list in self._user_timestamps.items():
            active = [t for t in ts_list if t > stale_cutoff]
            if active:
                self._user_timestamps[uid] = active
            else:
                users_to_del.append(uid)
        for uid in users_to_del:
            del self._user_timestamps[uid]

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        """Intercept event and apply rate limiting for CallbackQuery."""
        if not isinstance(event, CallbackQuery):
            return await handler(event, data)

        user = getattr(event, "from_user", None)
        if not user:
            return await handler(event, data)

        now = time.monotonic()
        self._cleanup_stale(now)

        user_id = user.id
        timestamps = self._user_timestamps.setdefault(user_id, [])

        cutoff = now - self.window_seconds
        # Keep only timestamps within window
        valid_timestamps = [t for t in timestamps if t > cutoff]
        self._user_timestamps[user_id] = valid_timestamps

        if len(valid_timestamps) >= self.max_clicks:
            # Drop request, send silent alert toast
            try:
                await event.answer("⏳ Не так быстро!", show_alert=False)
            except Exception:
                pass
            return None

        valid_timestamps.append(now)
        return await handler(event, data)
