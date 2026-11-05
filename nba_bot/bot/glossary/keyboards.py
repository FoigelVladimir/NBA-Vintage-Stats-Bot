"""Inline keyboards and callback data for NBA Metrics Knowledge Hub & Glossary."""
from bot.keyboards.markup_cache import make_button
from bot.keyboards.callback_cache import pack_callback
from bot.keyboards.callback_cache import CachedCallbackData as CallbackData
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
    explanations = get_all_explanations()
    buttons: list[list[InlineKeyboardButton]] = []

    # 2 buttons per row
    row: list[InlineKeyboardButton] = []
    for exp in explanations:
        metric_code = "ORTG_DRTG" if exp.code == "ORTG/DRTG" else exp.code
        cb = pack_callback(GlossaryNavCallback,
            action="detail",
            code=metric_code,
            back_player_id=back_player_id,
            back_to=back_to,
        )
        row.append(make_button(text=f"📌 {exp.code}", callback_data=cb))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    # Contextual bottom navigation
    bottom_row: list[InlineKeyboardButton] = []
    if back_to.startswith('s.'):
        from bot.players.keyboards import PlayerNavCallback
        _,player,year,page=back_to.split('.')
        year=int(year)
        bottom_row.append(make_button(text='⬅️ К сезону игрока',callback_data=pack_callback(PlayerNavCallback,
            player_id=int(player),action='season_detail',sub_key=f'{year}-{(year+1)%100:02d}',page=int(page))))
    elif back_to.startswith('c.'):
        bottom_row.append(make_button(text='⬅️ К сравнению', callback_data='cmpback:'+back_to))
    elif back_player_id != 0:
        from bot.players.keyboards import PlayerNavCallback
        bottom_row.append(
            make_button(
                text="⬅️ К статистике игрока",
                callback_data=pack_callback(PlayerNavCallback,
                    player_id=back_player_id,
                    action="advanced",
                    back_to=back_to,
                ),
            )
        )
    bottom_row.append(
        make_button(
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
    buttons: list[list[InlineKeyboardButton]] = [
        [
            make_button(
                text="📚 Все метрики глоссария",
                callback_data=pack_callback(GlossaryNavCallback,
                    action="list",
                    back_player_id=back_player_id,
                    back_to=back_to,
                ),
            )
        ]
    ]

    bottom_row: list[InlineKeyboardButton] = []
    if back_to.startswith('c.'):
        bottom_row.append(make_button(text='⬅️ К сравнению', callback_data='cmpback:'+back_to))
    elif back_player_id != 0:
        from bot.players.keyboards import PlayerNavCallback
        bottom_row.append(
            make_button(
                text="⬅️ К статистике игрока",
                callback_data=pack_callback(PlayerNavCallback,
                    player_id=back_player_id,
                    action="advanced",
                    back_to=back_to,
                ),
            )
        )
    bottom_row.append(
        make_button(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        )
    )
    buttons.append(bottom_row)

    return InlineKeyboardMarkup(inline_keyboard=buttons)
