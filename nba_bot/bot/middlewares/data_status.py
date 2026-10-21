"""Append local observation metadata consistently to Telegram screen responses."""
import logging

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, GetUpdates

from bot.services.screen_data_status import append_data_status
from bot.services.telegram_health import polling_health


class DataStatusMiddleware(BaseRequestMiddleware):
    async def __call__(self, make_request, bot, method):
        updates = {}
        if isinstance(getattr(method, "text", None), str):
            updates["text"] = append_data_status(method.text)
        if isinstance(getattr(method, "caption", None), str):
            updates["caption"] = append_data_status(method.caption, 1024)
        media = getattr(method, "media", None)
        if media is not None and isinstance(getattr(media, "caption", None), str):
            updates["media"] = media.model_copy(update={"caption": append_data_status(media.caption, 1024)})
        if updates:
            method = method.model_copy(update=updates)
        try:
            result = await make_request(bot, method)
            if isinstance(method, GetUpdates):
                polling_health.succeeded()
            return result
        except TelegramBadRequest as exc:
            if isinstance(method, AnswerCallbackQuery) and (
                "query is too old" in str(exc).lower()
                or "query id is invalid" in str(exc).lower()
            ):
                # Expired notification delivery must not abort screen navigation
                # or provoke a second failing acknowledgement in an error handler.
                logging.getLogger(__name__).info("Callback acknowledgement expired")
                return True
            if isinstance(method, GetUpdates):
                polling_health.failed(exc)
            raise
        except Exception as exc:
            if isinstance(method, GetUpdates):
                polling_health.failed(exc)
            raise
