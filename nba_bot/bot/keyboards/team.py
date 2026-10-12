"""Keyboard builders and typed CallbackData for Teams Hub navigation."""

from typing import Any, Final, Literal, Optional, Sequence

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.schemas.team import RosterPlayerDTO

TEAM_EMOJIS: Final[dict[str, str]] = {
    "ATL": "🦅",
    "BOS": "☘️",
    "BKN": "⚪️",
    "CHA": "🐝",
    "CHI": "🐂",
    "CLE": "⚔️",
    "DAL": "🐴",
    "DEN": "⛏",
    "DET": "🔧",
    "GSW": "🌉",
    "HOU": "🚀",
    "IND": "🏎",
    "LAC": "⛵️",
    "LAL": "👑",
    "MEM": "🐻",
    "MIA": "🔥",
    "MIL": "🦌",
    "MIN": "🐺",
    "NOP": "⚜️",
    "NYK": "🟠",
    "OKC": "⚡️",
    "ORL": "🪄",
    "PHI": "🔵",
    "PHX": "☀️",
    "POR": "🌲",
    "SAC": "👑",
    "SAS": "🤠",
    "TOR": "🦖",
    "UTA": "🎷",
    "WAS": "🧙",
}


class TeamNavCallback(CallbackData, prefix="team"):
    """Typed callback payload for Teams Hub transitions."""

    action: str  # "hub", "conf", "card", "roster", "stats", "standings", "menu"
    team_id: Optional[int] = None
    conference: Optional[str] = None
    page: int = 1
    season: Optional[str] = None
    origin_page: int = 0

    @classmethod
    def unpack(cls, value: str):
        # Accept both generations of keyboards already sent to Telegram.
        if value.startswith("team:") and len(value.split(":")) == 5:
            value += ":"
        if value.startswith("team:") and len(value.split(":")) == 6:
            value += ":0"
        return super().unpack(value)


class TeamRatingsCallback(CallbackData, prefix="team_ratings"):
    """Typed callback payload for league offensive and defensive ratings leaderboards."""

    metric: Literal["ortg", "drtg"] = "ortg"
    page: int = 1
    season: Optional[str] = None


def get_teams_hub_kb() -> InlineKeyboardMarkup:
    """Build the primary Teams Hub menu keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💰 Платежки",
                    callback_data=TeamNavCallback(action="payroll_rank").pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏀 Все команды",
                    callback_data=TeamNavCallback(
                        action="conf", conference="All"
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏀 Восточная конференция",
                    callback_data=TeamNavCallback(
                        action="conf", conference="East"
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏀 Западная конференция",
                    callback_data=TeamNavCallback(
                        action="conf", conference="West"
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="📊 Общая турнирная таблица",
                    callback_data=TeamNavCallback(
                        action="standings", conference="East"
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="📈 Рейтинги лиги (ORTG / DRTG)",
                    callback_data=TeamRatingsCallback(metric="ortg", page=1).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=TeamNavCallback(action="menu").pack(),
                )
            ],
        ]
    )


def get_conference_teams_kb(
    conference: str, teams: Sequence[Any]
) -> InlineKeyboardMarkup:
    """Build a 3-per-row grid of teams belonging to a specific conference."""
    buttons: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    for team in teams:
        t_id = team.id if hasattr(team, "id") else team["id"]
        abbr = (
            team.abbreviation
            if hasattr(team, "abbreviation")
            else team.get("abbreviation", "NBA")
        )
        emoji = TEAM_EMOJIS.get(abbr, "🏀")
        btn_text = f"{emoji} {abbr}"

        current_row.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=TeamNavCallback(
                    action="card",
                    team_id=t_id,
                    conference=conference,
                ).pack(),
            )
        )
        if len(current_row) == 3:
            buttons.append(current_row)
            current_row = []

    if current_row:
        buttons.append(current_row)

    # Navigation row
    buttons.append(
        [
            InlineKeyboardButton(
                text="⬅️ Назад к конференциям",
                callback_data=TeamNavCallback(action="hub").pack(),
            ),
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data=TeamNavCallback(action="menu").pack(),
            ),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_team_card_kb(
    team_id: int,
    conference: str = "East",
    is_favorite: bool = False,
    origin_page: int = 0,
) -> InlineKeyboardMarkup:
    """Build action keyboard for a single team's primary card with favorite toggle."""
    fav_text = (
        "❌ Удалить из избранного" if is_favorite else "⭐ Сделать любимым клубом"
    )
    fav_action = "fav_remove" if is_favorite else "fav_set"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="↩️ Рейтинг платежек",
                    callback_data=TeamNavCallback(
                        action="payroll_rank", page=origin_page or 1
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="💰 Платежка",
                    callback_data=TeamNavCallback(
                        action="payroll",
                        team_id=team_id,
                        conference=conference,
                        page=origin_page or 1,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="👥 Текущий состав",
                    callback_data=TeamNavCallback(
                        action="roster",
                        team_id=team_id,
                        conference=conference,
                        page=1,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="📊 Статистика команды",
                    callback_data=TeamNavCallback(
                        action="stats",
                        team_id=team_id,
                        conference=conference,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🏀 Игроки сезона",
                    callback_data=TeamNavCallback(
                        action="season_players",
                        team_id=team_id,
                        conference=conference,
                        page=1,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="📜 Сезоны команды",
                    callback_data=TeamNavCallback(
                        action="seasons", team_id=team_id, conference=conference
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=fav_text,
                    callback_data=TeamNavCallback(
                        action=fav_action,
                        origin_page=origin_page,
                        team_id=team_id,
                        conference=conference,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ К списку команд",
                    callback_data=TeamNavCallback(
                        action="conf", conference="All"
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=TeamNavCallback(action="menu").pack(),
                ),
            ],
        ]
    )


def get_team_roster_kb(
    team_id: int,
    players: Sequence[RosterPlayerDTO],
    page: int = 1,
    page_size: int = 6,
    conference: str = "East",
    action: str = "roster",
    season: Optional[str] = None,
    origin_page: int = 0,
) -> InlineKeyboardMarkup:
    """Build roster keyboard with player buttons leading to PlayerNavCallback with back_to context."""
    from bot.keyboards.player import PlayerNavCallback

    total_players = len(players)
    total_pages = max(1, (total_players + page_size - 1) // page_size)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_players = players[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []

    # Player buttons (2 per row or 1 per row for readability)
    for p in page_players:
        if not p.player_id:
            continue
        jersey_prefix = (
            f"#{p.jersey_number} "
            if p.jersey_number and p.jersey_number not in ("N/A", "—", "-")
            else ""
        )
        position = p.position if p.position and p.position != "N/A" else "—"
        btn_text = f"{jersey_prefix}{p.full_name} · {position}"
        buttons.append(
            [
                InlineKeyboardButton(
                    text=btn_text,
                    callback_data=PlayerNavCallback(
                        player_id=p.player_id,
                        action="card",
                        back_to=f"tc{team_id:x}.{'s' if action == 'season_players' else 'r'}.{season[:4] if season else '0'}.{current_page}.{origin_page}",
                    ).pack(),
                )
            ]
        )

    # Pagination row
    if total_pages > 1:
        pag_row: list[InlineKeyboardButton] = []
        if current_page > 1:
            pag_row.append(
                InlineKeyboardButton(
                    text="◀️ Пред.",
                    callback_data=TeamNavCallback(
                        action=action,
                        team_id=team_id,
                        conference=conference,
                        page=current_page - 1,
                        season=season,
                        origin_page=origin_page,
                    ).pack(),
                )
            )
        pag_row.append(
            InlineKeyboardButton(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data="noop",
            )
        )
        if current_page < total_pages:
            pag_row.append(
                InlineKeyboardButton(
                    text="След. ▶️",
                    callback_data=TeamNavCallback(
                        action=action,
                        team_id=team_id,
                        conference=conference,
                        page=current_page + 1,
                        season=season,
                        origin_page=origin_page,
                    ).pack(),
                )
            )
        buttons.append(pag_row)

    buttons.extend(
        get_team_section_back_kb(
            team_id, conference, season, origin_page
        ).inline_keyboard
    )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_team_section_back_kb(team_id, conference="East", season=None, origin_page=0):
    rows = []
    if season:
        rows.append(
            [
                InlineKeyboardButton(
                    text="⬅️ К сезонам команды",
                    callback_data=TeamNavCallback(
                        action="seasons",
                        team_id=team_id,
                        conference=conference,
                        page=origin_page or 1,
                    ).pack(),
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ В карточку команды",
                callback_data=TeamNavCallback(
                    action="card", team_id=team_id, conference=conference
                ).pack(),
            ),
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data=TeamNavCallback(action="menu").pack(),
            ),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_team_stats_kb(
    team_id: int, conference: str = "East", season=None, origin_page=0
):
    return get_team_section_back_kb(team_id, conference, season, origin_page)


def get_standings_kb(active_conf: str = "East") -> InlineKeyboardMarkup:
    """Build league standings switch keyboard."""
    east_badge = "🔹 Восток" if active_conf.lower() == "east" else "Восток"
    west_badge = "🔹 Запад" if active_conf.lower() == "west" else "Запад"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=east_badge,
                    callback_data=TeamNavCallback(
                        action="standings", conference="East"
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=west_badge,
                    callback_data=TeamNavCallback(
                        action="standings", conference="West"
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В меню команд",
                    callback_data=TeamNavCallback(action="hub").pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=TeamNavCallback(action="menu").pack(),
                ),
            ],
        ]
    )


def get_team_ratings_kb(
    metric: Literal["ortg", "drtg"] = "ortg",
    page: int = 1,
    total_pages: int = 3,
    season: Optional[str] = None,
) -> InlineKeyboardMarkup:
    """Build keyboard for league team ratings leaderboard with tabs and pagination."""
    ortg_text = "🔹 🎯 Атака (ORTG)" if metric == "ortg" else "🎯 Атака (ORTG)"
    drtg_text = "🔹 🛡 Защита (DRTG)" if metric == "drtg" else "🛡 Защита (DRTG)"

    tabs_row = [
        InlineKeyboardButton(
            text=ortg_text,
            callback_data=TeamRatingsCallback(
                metric="ortg", page=1, season=season
            ).pack(),
        ),
        InlineKeyboardButton(
            text=drtg_text,
            callback_data=TeamRatingsCallback(
                metric="drtg", page=1, season=season
            ).pack(),
        ),
    ]

    # Row 2: Pagination [ ◀️ Пред ] [ Стр. 1/3 ] [ След ▶️ ]
    prev_cb = (
        TeamRatingsCallback(metric=metric, page=page - 1, season=season).pack()
        if page > 1
        else "noop"
    )
    next_cb = (
        TeamRatingsCallback(metric=metric, page=page + 1, season=season).pack()
        if page < total_pages
        else "noop"
    )

    pag_row = [
        InlineKeyboardButton(text="◀️ Пред", callback_data=prev_cb),
        InlineKeyboardButton(text=f"Стр. {page}/{total_pages}", callback_data="noop"),
        InlineKeyboardButton(text="След ▶️", callback_data=next_cb),
    ]

    # Row 3: Return rows
    nav_rows: list[list[InlineKeyboardButton]] = []
    from bot.schemas.operations import current_season

    if season and season != current_season():
        nav_rows.append(
            [
                InlineKeyboardButton(
                    text=f"⬅️ Назад в {current_season()}",
                    callback_data=TeamRatingsCallback(
                        metric=metric, page=1, season=current_season()
                    ).pack(),
                )
            ]
        )

    nav_rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ В меню команд",
                callback_data=TeamNavCallback(action="hub").pack(),
            ),
            InlineKeyboardButton(
                text="🏠 Главное меню",
                callback_data=TeamNavCallback(action="menu").pack(),
            ),
        ]
    )

    return InlineKeyboardMarkup(inline_keyboard=[tabs_row, pag_row] + nav_rows)


def get_team_ratings_preseason_kb(
    metric: Literal["ortg", "drtg"] = "ortg",
    previous: str | None = None,
) -> InlineKeyboardMarkup:
    """Build keyboard for 2026-27 preseason status with button to view last completed season (2025-26)."""
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🏆 Итоги сезона {previous or '—'}",
                    callback_data=TeamRatingsCallback(
                        metric=metric, page=1, season=previous
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В меню команд",
                    callback_data=TeamNavCallback(action="hub").pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=TeamNavCallback(action="menu").pack(),
                ),
            ],
        ]
    )
    if previous is None:
        kb.inline_keyboard.pop(0)
    return kb
