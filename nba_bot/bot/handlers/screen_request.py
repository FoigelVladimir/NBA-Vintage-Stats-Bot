"""Bound callback work and prevent late results from replacing newer screens."""
import asyncio
import logging
from contextvars import ContextVar
from functools import wraps
from inspect import signature
from typing import Any, Awaitable, Callable, TypedDict

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    InaccessibleMessage,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
)


class ScreenState(TypedDict, total=False):
    generation: int
    active: set[str]
    edit_lock: asyncio.Lock
    completed_generation: int


ScreenKey = tuple[int, int]
_current: ContextVar[tuple[ScreenKey, int] | None] = ContextVar("screen_request", default=None)
_screens: dict[ScreenKey, ScreenState] = {}
_loading_actions = {"current", "career", "seasons", "season_detail", "gamelog", "advanced",
                    "roster", "stats", "standings"}
REQUEST_TIMEOUT = 60.0
LOADING_DELAY = 0.25


def is_current() -> bool:
    ticket = _current.get()
    return ticket is None or _screens.get(ticket[0], {}).get("generation") == ticket[1]


def navigation(callback_data: Any, retry: bool = False) -> InlineKeyboardMarkup:
    from bot.players.keyboards import PlayerNavCallback, get_back_to_card_kb
    from bot.teams.keyboards import get_team_section_back_kb, get_teams_hub_kb
    if isinstance(callback_data, PlayerNavCallback):
        kb = get_back_to_card_kb(callback_data.player_id, back_to=callback_data.back_to)
    elif getattr(callback_data, "team_id", 0):
        kb = get_team_section_back_kb(callback_data.team_id, callback_data.conference,
                                     getattr(callback_data, 'season', None), getattr(callback_data, 'origin_page', 0))
    else:
        kb = get_teams_hub_kb()
    if retry:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Повторить", callback_data=callback_data.pack())],
            *kb.inline_keyboard,
        ])
    return kb


async def edit(callback: CallbackQuery, text: str, reply_markup: InlineKeyboardMarkup | None,
               link_preview_options: LinkPreviewOptions | None = None, *, loading: bool = False) -> None:
    if not callback.message or not is_current():
        return
    ticket = _current.get()
    state = _screens.get(ticket[0]) if ticket is not None else None
    if state is not None:
        if loading and state.get("completed_generation") == ticket[1]:
            return
        if not loading:
            state["completed_generation"] = ticket[1]
    lock = state.setdefault("edit_lock", asyncio.Lock()) if state is not None else asyncio.Lock()
    async with lock:
        if not is_current() or (loading and state is not None and state.get("completed_generation") == ticket[1]):
            return
        await _edit(callback, text, reply_markup, link_preview_options)


async def _edit(callback: CallbackQuery, text: str, reply_markup: InlineKeyboardMarkup | None,
                link_preview_options: LinkPreviewOptions | None) -> None:
    try:
        if callback.message.photo:
            await callback.message.edit_caption(caption=text, reply_markup=reply_markup)
        else:
            options = {"text": text, "reply_markup": reply_markup}
            if link_preview_options is not None:
                options["link_preview_options"] = link_preview_options
            await callback.message.edit_text(**options)
    except TelegramBadRequest as error:
        if "message is not modified" not in str(error).lower() and is_current():
            await callback.message.answer(text=text, reply_markup=reply_markup)


async def show_error(callback: CallbackQuery, callback_data: Any) -> None:
    await edit(callback, "⚠️ Не удалось загрузить данные. Попробуйте ещё раз или вернитесь назад.",
               navigation(callback_data, retry=True))


def screen_request(handler: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    has_data = "callback_data" in signature(handler).parameters
    @wraps(handler)
    async def wrapped(callback, *args, **kwargs):
        # Some menu handlers have no callback-data parameter.
        callback_data = kwargs.get("callback_data") or (args[0] if has_data and args else None)
        message = callback.message
        if message is None or isinstance(message, InaccessibleMessage):
            await callback.answer("Откройте меню заново командой /start.", show_alert=True)
            return
        key = (message.chat.id, message.message_id)
        state = _screens.setdefault(key, {"generation": 0, "active": set()})
        signature = callback_data.pack() if callback_data is not None else callback.data
        if signature in state["active"]:
            await callback.answer("⏳ Этот запрос уже выполняется.")
            return
        action = getattr(callback_data, "action", "menu")
        if len(state["active"]) >= 3 and action in (_loading_actions | {"card"}):
            await callback.answer("⏳ Подождите завершения запроса или вернитесь назад.")
            return
        state["generation"] += 1
        state["active"].add(signature)
        token = _current.set((key, state["generation"]))
        from bot.services.screen_data_status import screen_reads
        evidence_token = screen_reads.set(())
        loader = None
        loading_timer = None
        try:
            await callback.answer()
            if action in _loading_actions:
                def loading_screen():
                    nonlocal loader
                    loader = asyncio.create_task(edit(callback, "⏳ Загружаю данные…",
                                                      navigation(callback_data), loading=True))
                # Fast screens need a timer handle, not a sleeping task and a
                # cancellation/join cycle. Slow screens retain the same feedback.
                loading_timer = asyncio.get_running_loop().call_later(LOADING_DELAY, loading_screen)
            async with asyncio.timeout(REQUEST_TIMEOUT):
                return await handler(callback, *args, **kwargs)
        except TimeoutError:
            if callback_data is not None:
                await show_error(callback, callback_data)
        except Exception as error:
            logging.getLogger(__name__).error("Screen request failed: %s", type(error).__name__)
            if callback_data is not None:
                await show_error(callback, callback_data)
        finally:
            if loading_timer is not None:
                loading_timer.cancel()
            if loader is not None:
                loader.cancel()
                await asyncio.gather(loader, return_exceptions=True)
            state["active"].discard(signature)
            _current.reset(token)
            screen_reads.reset(evidence_token)
            # Keep active screens; discard idle history to bound process memory.
            if len(_screens) > 512:
                for old_key in list(_screens):
                    if not _screens[old_key]["active"]:
                        del _screens[old_key]
    return wrapped
