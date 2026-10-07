"""Reject malformed callbacks before filters and database sessions."""
from aiogram import BaseMiddleware
from bot.security.callbacks import validate_raw_callback


class InputValidationMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        try:
            validate_raw_callback(event.data)
        except (ValueError, TypeError):
            await event.answer('Некорректный запрос. Откройте меню заново.', show_alert=True)
            return None
        return await handler(event, data)
