"""Serialize navigation against auto edits of the same Telegram message."""
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery

from bot.services.live_screen_updates import live_screen_updates


class LiveViewMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if not isinstance(event, CallbackQuery) or event.message is None:
            return await handler(event, data)
        chat_id, message_id = event.message.chat.id, event.message.message_id
        async with live_screen_updates.message_lock(chat_id, message_id):
            live_screen_updates.cancel(chat_id, message_id)
            return await handler(event, data)
