"""Buttons and callbacks for player comparisons."""

from typing import Any, Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.keyboards.callback_cache import CachedCallbackData as CallbackData
from bot.keyboards.callback_cache import pack_callback
from bot.keyboards.markup_cache import make_button
from bot.players.keyboards import PlayerNavCallback


class CompareNavCallback(CallbackData, prefix="cmp"):
    """Typed callback payload for Head-to-Head comparison flows."""
    action: str  # "start", "pick", "retry", "cancel", "career", "season"
    p1: int
    p2: int = 0
    mode: str = "career"


def get_compare_cancel_kb(player1_id: int) -> InlineKeyboardMarkup:
    """Build cancel button keyboard for comparison FSM input prompt."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_button(
                    text="❌ Отмена",
                    callback_data=pack_callback(CompareNavCallback, action="cancel", p1=player1_id),
                )
            ]
        ]
    )


def get_compare_candidates_kb(player1_id: int, candidates: Sequence[Any]) -> InlineKeyboardMarkup:
    """Build selection keyboard when search returns multiple second player candidates."""
    rows: list[list[InlineKeyboardButton]] = []
    for c in candidates[:5]:
        if isinstance(c, dict):
            c_id = int(c.get("id") or 0)
            name = str(c.get("full_name") or "Player")
            is_active = c.get("is_active")
        else:
            c_id = int(getattr(c, "id", getattr(c, "player_id", 0)))
            name = str(getattr(c, "full_name", getattr(c, "name", "Player")))
            is_active = getattr(c, "is_active", None)

        badge = "🟡" if is_active is None else "🟢" if is_active else "⚪️"
        btn_text = f"{badge} {name}"
        rows.append([
            make_button(
                text=btn_text,
                callback_data=pack_callback(CompareNavCallback, action="pick", p1=player1_id, p2=c_id),
            )
        ])
    rows.append([
        make_button(
            text="❌ Отмена",
            callback_data=pack_callback(CompareNavCallback, action="cancel", p1=player1_id),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_compare_mode_kb(player1_id: int, player2_id: int) -> InlineKeyboardMarkup:
    """Build mode selection keyboard after confirming second player."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_button(
                    text="🏆 За всю карьеру",
                    callback_data=pack_callback(CompareNavCallback,
                        action="career", p1=player1_id, p2=player2_id, mode="career"
                    ),
                ),
                make_button(
                    text="🗓 По сезонам",
                    callback_data=pack_callback(CompareNavCallback,
                        action="season", p1=player1_id, p2=player2_id, mode="season"
                    ),
                ),
            ],
            [
                make_button(
                    text="❌ Отмена",
                    callback_data=pack_callback(CompareNavCallback, action="cancel", p1=player1_id),
                )
            ],
        ]
    )


def get_compare_screen_kb(
    player1_id: int,
    player2_id: int,
    current_mode: str = "career",
    season1: str | None = None,
    season2: str | None = None,
) -> InlineKeyboardMarkup:
    """Build action buttons below the Head-to-Head comparison screen."""
    if current_mode == "career":
        mode_btn = make_button(
            text="🗓 Сравнить по сезонам",
            callback_data=pack_callback(CompareNavCallback,
                action="season", p1=player1_id, p2=player2_id, mode="season"
            ),
        )
    else:
        mode_btn = make_button(
            text="🏆 Сравнить за всю карьеру",
            callback_data=pack_callback(CompareNavCallback,
                action="career", p1=player1_id, p2=player2_id, mode="career"
            ),
        )

    from bot.glossary.keyboards import GlossaryNavCallback
    from bot.comparison.navigation_context import pack_context
    context = pack_context(player1_id, player2_id, current_mode, season1, season2)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [mode_btn],
            [make_button(text="💡 Что означают метрики?",
                callback_data=pack_callback(GlossaryNavCallback, action='list', back_to=context))],
            [
                make_button(
                    text="🔄 Сменить второго игрока",
                    callback_data=pack_callback(CompareNavCallback, action="retry", p1=player1_id, p2=player2_id),
                )
            ],
            [
                make_button(
                    text="⬅️ Назад в карточку первого игрока",
                    callback_data=pack_callback(PlayerNavCallback, player_id=player1_id, action="card"),
                )
            ],
            [
                make_button(
                    text="🏠 Главное меню",
                    callback_data=pack_callback(PlayerNavCallback, player_id=player1_id, action="menu"),
                )
            ],
        ]
    )
