"""Keyboards and CallbackData for the Historical Seasons Archive Hub."""
from typing import Any, Optional, Sequence
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.schemas.archive import AllNBATeamDTO, SeasonArchiveDTO


class ArchiveNavCallback(CallbackData, prefix="arch"):
    """Typed callback payload for Historical Archive navigation."""
    action: str  # "menu", "decade", "season", "all_nba", "all_star"
    decade: Optional[str] = None  # e.g. "1990s", "2020s"
    season_id: Optional[str] = None  # e.g. "1995-96"


DECADES_LIST: list[tuple[str, str]] = [
    ("2020-е", "2020s"),
    ("2010-е", "2010s"),
    ("2000-е", "2000s"),
    ("1990-е", "1990s"),
    ("1980-е", "1980s"),
    ("1970-е", "1970s"),
    ("1960-е", "1960s"),
    ("1950-е и 40-е", "1950s & 40s"),
]


def get_decades_kb() -> InlineKeyboardMarkup:
    """Build the primary archive menu grid for selecting decades."""
    buttons: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="2020-е",
                callback_data=ArchiveNavCallback(action="decade", decade="2020s").pack(),
            ),
            InlineKeyboardButton(
                text="2010-е",
                callback_data=ArchiveNavCallback(action="decade", decade="2010s").pack(),
            ),
            InlineKeyboardButton(
                text="2000-е",
                callback_data=ArchiveNavCallback(action="decade", decade="2000s").pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text="1990-е",
                callback_data=ArchiveNavCallback(action="decade", decade="1990s").pack(),
            ),
            InlineKeyboardButton(
                text="1980-е",
                callback_data=ArchiveNavCallback(action="decade", decade="1980s").pack(),
            ),
            InlineKeyboardButton(
                text="1970-е",
                callback_data=ArchiveNavCallback(action="decade", decade="1970s").pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text="1960-е",
                callback_data=ArchiveNavCallback(action="decade", decade="1960s").pack(),
            ),
            InlineKeyboardButton(
                text="1950-е и 40-е",
                callback_data=ArchiveNavCallback(action="decade", decade="1950s & 40s").pack(),
            ),
        ],
        [
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data=ArchiveNavCallback(action="menu").pack(),
            )
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_decade_seasons_kb(
    decade: str,
    seasons: Sequence[Any],
) -> InlineKeyboardMarkup:
    """Build a 3-per-row grid of seasons belonging to a specific decade."""
    buttons: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    for s in seasons:
        s_id = s.season_id if hasattr(s, "season_id") else s["season_id"]
        current_row.append(
            InlineKeyboardButton(
                text=f"🏆 {s_id}",
                callback_data=ArchiveNavCallback(
                    action="season",
                    decade=decade,
                    season_id=s_id,
                ).pack(),
            )
        )
        if len(current_row) == 3:
            buttons.append(current_row)
            current_row = []

    if current_row:
        buttons.append(current_row)

    # Navigation row
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ К эпохам",
            callback_data=ArchiveNavCallback(action="menu").pack(),
        ),
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="arch_main_menu",
        ),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_season_card_kb(season_id: str, decade: str) -> InlineKeyboardMarkup:
    """Build action keyboard for a single historical season card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎖 Сборные All-NBA",
                    callback_data=ArchiveNavCallback(
                        action="all_nba",
                        season_id=season_id,
                        decade=decade,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="⭐ All-Star Game",
                    callback_data=ArchiveNavCallback(
                        action="all_star",
                        season_id=season_id,
                        decade=decade,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К списку сезонов",
                    callback_data=ArchiveNavCallback(
                        action="decade",
                        decade=decade,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="arch_main_menu",
                ),
            ],
        ]
    )


def get_all_nba_kb(
    season_id: str,
    teams: Sequence[AllNBATeamDTO],
    decade: str,
) -> InlineKeyboardMarkup:
    """Build interactive keyboard with clickable player buttons leading to player cards."""
    from bot.keyboards.player import PlayerNavCallback

    clean_season = season_id.replace("-", "_")
    buttons: list[list[InlineKeyboardButton]] = []

    # Player buttons grouped 2 per row
    player_buttons: list[InlineKeyboardButton] = []
    for team in teams:
        team_emoji = "🥇" if team.team_number == 1 else "🥈"
        for p in team.players:
            player_buttons.append(
                InlineKeyboardButton(
                    text=f"{team_emoji} {p.full_name} ({p.position})",
                    callback_data=PlayerNavCallback(
                        player_id=p.player_id,
                        action="card",
                        back_to=f"allnba_{clean_season}_{decade.replace(' ', '')}",
                    ).pack(),
                )
            )
            if len(player_buttons) == 2:
                buttons.append(player_buttons)
                player_buttons = []

    if player_buttons:
        buttons.append(player_buttons)

    # Navigation row
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ В карточку сезона",
            callback_data=ArchiveNavCallback(
                action="season",
                season_id=season_id,
                decade=decade,
            ).pack(),
        ),
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="arch_main_menu",
        ),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_all_star_kb(season_id: str, decade: str) -> InlineKeyboardMarkup:
    """Build navigation keyboard for All-Star Game summary screen."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ В карточку сезона",
                    callback_data=ArchiveNavCallback(
                        action="season",
                        season_id=season_id,
                        decade=decade,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="arch_main_menu",
                ),
            ],
        ]
    )
