"""Keyboards for Head-to-Head player comparison flow."""
from typing import Any, Sequence
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.keyboards.player import (
    CompareNavCallback,
    get_compare_cancel_kb,
    get_compare_candidates_kb,
    get_compare_mode_kb,
    get_compare_screen_kb,
)

__all__ = [
    "CompareNavCallback",
    "get_compare_cancel_kb",
    "get_compare_candidates_kb",
    "get_compare_mode_kb",
    "get_compare_screen_kb",
]
