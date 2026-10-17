from unittest.mock import patch

import pytest
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from tests.load.scenarios import Action, make_update
from tests.load.transport import OfflineTelegramSession, responses


@pytest.mark.asyncio
@pytest.mark.parametrize('rendered', [False, True])
async def test_rendered_transport_serializes_sdk_and_revalidates_real_keyboard(rendered):
    session = OfflineTelegramSession(rendered_transport=rendered)
    bot = Bot(token='123456789:AA_LOAD_PLACEHOLDER_NEVER_POLL', session=session)
    captured = []
    token = responses.set(captured)
    markup = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text='Season', callback_data='fixture:season')]])
    try:
        with patch.object(AiohttpSession, 'build_form_data', autospec=True,
                          side_effect=AiohttpSession.build_form_data) as serialize:
            await bot.send_message(7, 'A rendered screen', reply_markup=markup)
        assert serialize.call_count == int(rendered)
        assert ('message' in captured[-1]) is rendered
        if rendered:
            wire = captured[-1]['message']
            update = make_update(Action('fixture', True, 'fixture:season'), 7, 1,
                                 bot=bot, previous_message=wire)
            query = update.callback_query
            assert query.bot is bot and query.message.chat.id == 7
            assert query.message.text == 'A rendered screen'
            assert query.message.reply_markup.inline_keyboard[0][0].callback_data == 'fixture:season'
    finally:
        responses.reset(token)
        await bot.session.close()


@pytest.mark.asyncio
async def test_rendered_photo_callbacks_keep_caption_shape_without_downloads():
    session = OfflineTelegramSession(rendered_transport=True)
    bot = Bot(token='123456789:AA_LOAD_PLACEHOLDER_NEVER_POLL', session=session)
    captured = []
    token = responses.set(captured)
    try:
        photo = await bot.send_photo(7, 'https://example.com/no-download.jpg', caption='Before')
        assert captured[-1]['message']['photo']
        await bot.edit_message_caption(chat_id=7, message_id=photo.message_id, caption='After')
        assert captured[-1]['message']['photo'] and captured[-1]['text'] == 'After'
    finally:
        responses.reset(token)
        await bot.session.close()
