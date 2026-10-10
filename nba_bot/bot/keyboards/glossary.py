"""Inline keyboards and callback data for NBA Metrics Knowledge Hub & Glossary."""
from typing import Optional
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.analytics.glossary import get_all_explanations


class GlossaryNavCallback(CallbackData, prefix="glos"):
    """Typed callback payload for glossary navigation."""
    action: str  # "list", "detail", "back_player"
    code: str = ""  # Metric code (e.g. "TS%", "GmSc")
    back_player_id: int = 0  # Optional context for returning to player card
    back_to: str = ""


def get_glossary_overview_kb(
    back_player_id: int = 0,
    back_to: str = ""
) -> InlineKeyboardMarkup:
    """Build grid of available metrics for interactive glossary overview."""
    if back_player_id == 0 and back_to.startswith("ai_season_"):
        try:
            parts = back_to.split("_")
            if len(parts) >= 3 and parts[2].isdigit():
                back_player_id = int(parts[2])
        except (IndexError, ValueError):
            pass

    explanations = get_all_explanations()
    buttons: list[list[InlineKeyboardButton]] = []

    # 2 buttons per row
    row: list[InlineKeyboardButton] = []
    for exp in explanations:
        metric_code = "ORTG_DRTG" if exp.code == "ORTG/DRTG" else exp.code
        cb = GlossaryNavCallback(
            action="detail",
            code=metric_code,
            back_player_id=back_player_id,
            back_to=back_to,
        ).pack()
        row.append(InlineKeyboardButton(text=f"📌 {exp.code}", callback_data=cb))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    # Contextual bottom navigation
    bottom_row: list[InlineKeyboardButton] = []
    if back_to.startswith('s.'):
        from bot.keyboards.player import PlayerNavCallback
        _,player,year,page=back_to.split('.')
        year=int(year)
        bottom_row.append(InlineKeyboardButton(text='⬅️ К сезону игрока',callback_data=PlayerNavCallback(
            player_id=int(player),action='season_detail',sub_key=f'{year}-{(year+1)%100:02d}',page=int(page)).pack()))
    elif back_to.startswith('c.'):
        bottom_row.append(InlineKeyboardButton(text='⬅️ К сравнению', callback_data='cmpback:'+back_to))
    elif back_player_id != 0:
        from bot.keyboards.player import PlayerNavCallback
        if back_to.startswith("ai_season_"):
            parts = back_to.split("_")
            target_season = parts[3] if len(parts) >= 4 else ""
            bottom_row.append(
                InlineKeyboardButton(
                    text="⬅️ В AI-аналитику",
                    callback_data=PlayerNavCallback(
                        player_id=back_player_id,
                        action="ai_season_select",
                        season=target_season,
                        back_to=back_to,
                    ).pack(),
                )
            )
        else:
            bottom_row.append(
                InlineKeyboardButton(
                    text="⬅️ К статистике игрока",
                    callback_data=PlayerNavCallback(
                        player_id=back_player_id,
                        action="advanced",
                        back_to=back_to,
                    ).pack(),
                )
            )
    bottom_row.append(
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        )
    )
    buttons.append(bottom_row)

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_metric_detail_kb(
    code: str,
    back_player_id: int = 0,
    back_to: str = ""
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for single metric detail explanation."""
    if back_player_id == 0 and back_to.startswith("ai_season_"):
        try:
            parts = back_to.split("_")
            if len(parts) >= 3 and parts[2].isdigit():
                back_player_id = int(parts[2])
        except (IndexError, ValueError):
            pass

    buttons: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="📚 Все метрики глоссария",
                callback_data=GlossaryNavCallback(
                    action="list",
                    back_player_id=back_player_id,
                    back_to=back_to,
                ).pack(),
            )
        ]
    ]

    bottom_row: list[InlineKeyboardButton] = []
    if back_to.startswith('c.'):
        bottom_row.append(InlineKeyboardButton(text='⬅️ К сравнению', callback_data='cmpback:'+back_to))
    elif back_player_id != 0:
        from bot.keyboards.player import PlayerNavCallback
        if back_to.startswith("ai_season_"):
            parts = back_to.split("_")
            target_season = parts[3] if len(parts) >= 4 else ""
            bottom_row.append(
                InlineKeyboardButton(
                    text="⬅️ В AI-аналитику",
                    callback_data=PlayerNavCallback(
                        player_id=back_player_id,
                        action="ai_season_select",
                        season=target_season,
                        back_to=back_to,
                    ).pack(),
                )
            )
        else:
            bottom_row.append(
                InlineKeyboardButton(
                    text="⬅️ К статистике игрока",
                    callback_data=PlayerNavCallback(
                        player_id=back_player_id,
                        action="advanced",
                        back_to=back_to,
                    ).pack(),
                )
            )
    bottom_row.append(
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        )
    )
    buttons.append(bottom_row)

    return InlineKeyboardMarkup(inline_keyboard=buttons)
