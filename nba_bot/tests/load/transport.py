"""Typed offline Telegram responses, attributed to each request with ContextVar."""
from contextvars import ContextVar
from datetime import datetime, timezone

from aiogram.client.session.base import BaseSession
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.methods import (
    AnswerCallbackQuery,
    DeleteMessage,
    EditMessageReplyMarkup,
    EditMessageText,
    EditMessageCaption,
    GetMe,
    SendChatAction,
    SendMessage,
    SendPhoto,
)
from aiogram.types import Chat, InlineKeyboardMarkup, Message, PhotoSize, User

responses: ContextVar[list | None] = ContextVar("load_responses", default=None)


class OfflineTelegramSession(BaseSession):
    def __init__(self, *, rendered_transport=False):
        super().__init__()
        self.rendered_transport = rendered_transport
        self.bot_user = User(id=123456789, is_bot=True, first_name="OfflineLoadBot")
        self.counter = 1000

    async def make_request(self, bot, method, timeout=None):
        if self.rendered_transport:
            # Exercise the SDK's real outbound parameter/markup serialization,
            # while keeping HTTP, token use and file downloads disabled.
            AiohttpSession.build_form_data(self, bot, method)
        captured = responses.get()
        if isinstance(method, GetMe):
            return self.bot_user
        if isinstance(method, AnswerCallbackQuery):
            if captured is not None and method.text:
                captured.append({"alert": method.text})
            return True
        if isinstance(method, (DeleteMessage, SendChatAction)):
            return True
        if isinstance(method, (SendMessage, EditMessageText, EditMessageCaption, SendPhoto, EditMessageReplyMarkup)):
            text = getattr(method, "text", None) or getattr(method, "caption", None) or ""
            if captured is not None:
                captured.append({"text": text, "method": type(method).__name__,
                                 "buttons": [button.callback_data for row in method.reply_markup.inline_keyboard
                                             for button in row if button.callback_data]
                                 if isinstance(method.reply_markup, InlineKeyboardMarkup) else []})
            self.counter += 1
            markup = method.reply_markup if isinstance(method.reply_markup, InlineKeyboardMarkup) else None
            message = Message(
                message_id=getattr(method, "message_id", None) or self.counter,
                date=datetime.now(timezone.utc), chat=Chat(id=method.chat_id, type="private"),
                from_user=self.bot_user,
                text=None if self.rendered_transport and isinstance(method, (SendPhoto, EditMessageCaption)) else text,
                caption=text if self.rendered_transport and isinstance(method, (SendPhoto, EditMessageCaption)) else None,
                reply_markup=markup,
                photo=[PhotoSize(file_id="offline", file_unique_id="offline", width=1, height=1)]
                if isinstance(method, (SendPhoto, EditMessageCaption)) else None,
            )
            if self.rendered_transport and captured is not None:
                captured[-1]['message'] = message.model_dump(mode='json', by_alias=True, exclude_none=True)
            return message
        # Unexpected Telegram methods must not silently count as success.
        raise NotImplementedError(type(method).__name__)

    async def close(self):
        pass

    async def stream_content(self, url, **kwargs):
        raise PermissionError("Photo downloads forbidden by load stand")
        yield b""  # BaseSession requires an async generator.
