"""Append local observation metadata consistently to Telegram screen responses."""
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from bot.services.screen_data_status import append_data_status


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
        return await make_request(bot, method)
