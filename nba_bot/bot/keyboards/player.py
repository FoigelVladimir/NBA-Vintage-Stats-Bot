"""Keyboard builders and typed CallbackData for player card navigation."""
from typing import Any, Optional, Sequence
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from pydantic import model_validator

from bot.schemas.stats import PlayerSeasonSummaryDTO


def _resolve_decade_from_season(season_id: str) -> str:
    """Derive historical decade label from season string."""
    clean = season_id.split("-")[0] if "-" in season_id else season_id
    if clean.isdigit():
        y = int(clean)
        if y >= 2020:
            return "2020s"
        elif y >= 2010:
            return "2010s"
        elif y >= 2000:
            return "2000s"
        elif y >= 1990:
            return "1990s"
        elif y >= 1980:
            return "1980s"
        elif y >= 1970:
            return "1970s"
        elif y >= 1960:
            return "1960s"
        else:
            return "1950s & 40s"
    return "1990s"


class PlayerNavCallback(CallbackData, prefix="pnav"):
    """Typed callback payload for player interactive card transitions."""
    player_id: int
    action: str  # "card", "current", "career", "seasons", "season_detail", "gamelog", "advanced", "back_search", "menu", "ai_insight", "ai_seasons", "ai_season_select"
    sub_key: str = ""  # Optional season_id or sub-context
    page: int = 1
    back_to: str = ""  # Context for seamless cross-linking (e.g. "team_roster:1610612738:East")

    @model_validator(mode="before")
    @classmethod
    def _remap_season(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "season" in data and not data.get("sub_key"):
                data["sub_key"] = data.pop("season")
        return data

    @property
    def season(self) -> str:
        return self.sub_key


def get_player_card_kb(
    player_id: int,
    is_active: Optional[bool],
    back_to: str = "",
    latest_team_id: Optional[int] = None,
    season: Optional[str] = None,
) -> InlineKeyboardMarkup:
    """Build the primary 5-branch interactive navigation keyboard for a player's card."""
    buttons: list[list[InlineKeyboardButton]] = []

    # Row 1: Current Season (if active) and Career Totals
    row_1: list[InlineKeyboardButton] = []
    if is_active:
        row_1.append(
            InlineKeyboardButton(
                text="📊 Текущий сезон",
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="current",
                    back_to=back_to,
                ).pack()
            )
        )
    row_1.append(
        InlineKeyboardButton(
            text="🏆 Карьера",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="career",
                back_to=back_to,
            ).pack()
        )
    )
    buttons.append(row_1)
    if is_active:
        buttons.append([InlineKeyboardButton(text="💰 Контракт", callback_data=PlayerNavCallback(
            player_id=player_id, action="contract", back_to=back_to).pack())])

    # Row 2: Seasons List and Game Log
    season_buttons = [
        InlineKeyboardButton(
            text="🗓 Сезоны",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="seasons",
                page=1,
                back_to=back_to,
            ).pack()
        ),
    ]
    if is_active is not False:
        season_buttons.append(InlineKeyboardButton(
            text="📅 Game Log",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="gamelog",
                back_to=back_to,
            ).pack()
        ))
    buttons.append(season_buttons)

    # Pilot release exposes historical statistics; AI is outside its scope.
    buttons.append([
        InlineKeyboardButton(
            text="📈 Advanced Stats",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="advanced",
                back_to=back_to,
            ).pack()
        ),
    ])

    # Row 4: Head-to-Head Comparison & Stats Glossary
    buttons.append([
        InlineKeyboardButton(
            text="⚖️ Сравнить с другим игроком",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="compare",
                back_to=back_to,
            ).pack()
        )
    ])
    buttons.append([
        InlineKeyboardButton(
            text="💡 Справка по статам",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="glossary",
                back_to=back_to,
            ).pack()
        )
    ])

    # Row 5: Navigation Back / Main Menu
    if back_to.startswith("pay_"):
        from bot.keyboards.team import TeamNavCallback
        _, team_id, page = back_to.split("_")
        back_btn = InlineKeyboardButton(text="⬅️ В платежку команды", callback_data=TeamNavCallback(
            action="payroll", team_id=int(team_id), page=int(page)).pack())
    elif back_to.startswith("tc"):
        from bot.keyboards.team import TeamNavCallback
        context = back_to[2:].split(".")
        team_id = int(context[0], 16)
        year = int(context[2])
        season = f"{year}-{(year+1)%100:02d}" if year else None
        back_btn = InlineKeyboardButton(text="⬅️ К списку игроков команды",callback_data=TeamNavCallback(
            action="season_players" if context[1] == "s" else "roster", team_id=team_id,
            season=season, page=int(context[3]), origin_page=int(context[4])).pack())
    elif back_to.startswith("troster_") or back_to.startswith("team_roster:"):
        from bot.keyboards.team import TeamNavCallback
        clean_back = back_to.replace(":", "_").replace("team_roster_", "troster_")
        parts = clean_back.split("_")
        team_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        if team_id == 0 and latest_team_id:
            team_id = latest_team_id
        conf = parts[2] if len(parts) > 2 else "East"
        back_btn = InlineKeyboardButton(
            text="⬅️ В ростер команды",
            callback_data=TeamNavCallback(
                action="roster",
                team_id=team_id,
                conference=conf,
            ).pack(),
        )
    elif back_to.startswith("allnba_") or back_to.startswith("all_nba"):
        from bot.keyboards.archive import ArchiveNavCallback
        clean = back_to.replace("all_nba:", "allnba_")
        parts = clean.split("_")
        if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
            season_id = f"{parts[1]}-{parts[2]}"
            decade = parts[3] if len(parts) > 3 else _resolve_decade_from_season(season_id)
        elif len(parts) >= 2 and "-" in parts[1]:
            season_id = parts[1]
            decade = parts[2] if len(parts) > 2 else _resolve_decade_from_season(season_id)
        else:
            season_id = "1995-96"
            decade = "1990s"
        back_btn = InlineKeyboardButton(
            text="⬅️ В сборные All-NBA",
            callback_data=ArchiveNavCallback(
                action="all_nba",
                season_id=season_id,
                decade=decade,
            ).pack(),
        )
    elif back_to.startswith("allstar_") or back_to.startswith("all_star"):
        from bot.keyboards.archive import ArchiveNavCallback
        clean = back_to.replace("all_star:", "allstar_")
        parts = clean.split("_")
        if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
            season_id = f"{parts[1]}-{parts[2]}"
            decade = parts[3] if len(parts) > 3 else _resolve_decade_from_season(season_id)
        elif len(parts) >= 2 and "-" in parts[1]:
            season_id = parts[1]
            decade = parts[2] if len(parts) > 2 else _resolve_decade_from_season(season_id)
        else:
            season_id = "1995-96"
            decade = "1990s"
        back_btn = InlineKeyboardButton(
            text="⬅️ В All-Star Game",
            callback_data=ArchiveNavCallback(
                action="all_star",
                season_id=season_id,
                decade=decade,
            ).pack(),
        )
    elif back_to.startswith("allrookie_") or back_to.startswith("all_rookie"):
        from bot.keyboards.archive import ArchiveRookieCallback
        clean = back_to.replace("all_rookie:", "allrookie_").replace("all_rookie_", "allrookie_")
        parts = clean.split("_")
        if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
            season_id = f"{parts[1]}-{parts[2]}"
            decade = parts[3] if len(parts) > 3 else _resolve_decade_from_season(season_id)
        elif len(parts) >= 2 and "-" in parts[1]:
            season_id = parts[1]
            decade = parts[2] if len(parts) > 2 else _resolve_decade_from_season(season_id)
        else:
            season_id = "2003-04"
            decade = "2000s"
        back_btn = InlineKeyboardButton(
            text="⬅️ В сборную новичков",
            callback_data=ArchiveRookieCallback(
                season_id=season_id,
                decade=decade,
            ).pack(),
        )
    elif back_to.startswith("alldef_") or back_to.startswith("all_defensive") or back_to.startswith("alldefensive_"):
        from bot.keyboards.archive import ArchiveDefensiveCallback
        clean = back_to.replace("all_defensive:", "alldef_").replace("all_defensive_", "alldef_").replace("alldefensive_", "alldef_")
        parts = clean.split("_")
        if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
            season_id = f"{parts[1]}-{parts[2]}"
            decade = parts[3] if len(parts) > 3 else _resolve_decade_from_season(season_id)
        elif len(parts) >= 2 and "-" in parts[1]:
            season_id = parts[1]
            decade = parts[2] if len(parts) > 2 else _resolve_decade_from_season(season_id)
        else:
            season_id = "1995-96"
            decade = "1990s"
        back_btn = InlineKeyboardButton(
            text="⬅️ В защитные сборные",
            callback_data=ArchiveDefensiveCallback(
                season_id=season_id,
                decade=decade,
            ).pack(),
        )
    elif back_to.startswith("hist_roster_") or back_to.startswith("hist_roster:"):
        from bot.keyboards.archive import ArchiveRosterCallback
        clean_back = back_to.replace("hist_roster:", "hist_roster_")
        parts = clean_back.split("_")
        team_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        if len(parts) >= 5 and parts[3].isdigit() and parts[4].isdigit():
            season_id = f"{parts[3]}-{parts[4]}"
            decade = parts[5] if len(parts) > 5 else "1990s"
        elif len(parts) >= 4:
            season_id = parts[3]
            decade = parts[4] if len(parts) > 4 else "1990s"
        else:
            season_id = "1995-96"
            decade = "1990s"
        back_btn = InlineKeyboardButton(
            text=f"⬅️ В ростер сезона {season_id}",
            callback_data=ArchiveRosterCallback(
                team_id=team_id,
                season_id=season_id,
                decade=decade,
                page=1,
            ).pack(),
        )
    elif back_to.startswith("boxscore_"):
        from bot.keyboards.scoreboard import BoxScoreNavCallback
        parts = back_to.split("_")
        bs_game_id = parts[1] if len(parts) > 1 else ""
        bs_side = parts[2] if len(parts) > 2 else "home"
        bs_page = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 1
        back_btn = InlineKeyboardButton(
            text="⬅️ В протокол матча",
            callback_data=BoxScoreNavCallback(
                game_id=bs_game_id,
                team_side=bs_side,
                page=bs_page,
            ).pack(),
        )
    elif back_to.startswith("draft_"):
        from bot.keyboards.archive import ArchiveDraftCallback
        parts = back_to.split("_")
        if len(parts) >= 5 and parts[1].isdigit() and parts[2].isdigit():
            season_id = f"{parts[1]}-{parts[2]}"
            round_num = int(parts[3]) if parts[3].isdigit() else 1
            page_num = int(parts[4]) if parts[4].isdigit() else 1
        elif len(parts) >= 4 and "-" in parts[1]:
            season_id = parts[1]
            round_num = int(parts[2]) if parts[2].isdigit() else 1
            page_num = int(parts[3]) if parts[3].isdigit() else 1
        elif len(parts) >= 2:
            season_id = parts[1]
            round_num = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 1
            page_num = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 1
        else:
            season_id = "2024-25"
            round_num = 1
            page_num = 1

        decade = _resolve_decade_from_season(season_id)
        back_btn = InlineKeyboardButton(
            text=f"⬅️ В драфт {season_id}",
            callback_data=ArchiveDraftCallback(
                season_id=season_id,
                round_num=round_num,
                page=page_num,
                decade=decade,
            ).pack(),
        )
    else:
        back_btn = InlineKeyboardButton(
            text="⬅️ Назад к поиску",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="back_search",
                back_to=back_to,
            ).pack(),
        )

    buttons.append([
        back_btn,
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="menu",
            ).pack(),
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_advanced_stats_kb(player_id: int, back_to: str = "") -> InlineKeyboardMarkup:
    """Build navigation keyboard for Advanced Stats screen including link to glossary."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💡 Справка по статам",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="glossary",
                        back_to=back_to,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    ).pack(),
                )
            ],
        ]
    )


def get_player_ai_insight_kb(
    player_id: int,
    back_to: str = "",
    season: str = "",
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for AI Analytics view with change season, glossary, back and home buttons."""
    glossary_back_to = f"ai_season_{player_id}_{season}" if season else (back_to or f"ai_season_{player_id}")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🗓 Сменить сезон",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="ai_seasons",
                        back_to=back_to,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="💡 Справка по статам",
                    callback_data=f"glossary:hub:{glossary_back_to}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В карточку игрока",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="menu",
                    ).pack(),
                ),
            ],
        ]
    )


# Alias for AI Lab screen navigation
get_player_rating_kb = get_player_ai_insight_kb


def get_ai_seasons_paginator_kb(
    player_id: int,
    seasons: Sequence[PlayerSeasonSummaryDTO],
    page: int = 1,
    page_size: int = 8,
    back_to: str = "",
) -> InlineKeyboardMarkup:
    """Build a paginated grid keyboard for AI Lab season selection."""
    total_seasons = len(seasons)
    total_pages = max(1, (total_seasons + page_size - 1) // page_size)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_seasons = seasons[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []

    # Grid of seasons (3–4 buttons per row)
    grid_row: list[InlineKeyboardButton] = []
    for s in page_seasons:
        grid_row.append(
            InlineKeyboardButton(
                text=s.season_id,
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="ai_season_select",
                    season=s.season_id,
                    back_to=back_to,
                ).pack(),
            )
        )
        if len(grid_row) == 4:
            buttons.append(grid_row)
            grid_row = []

    if grid_row:
        buttons.append(grid_row)

    # Pagination navigation row (only if more than 1 page)
    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if current_page > 1:
            nav_row.append(
                InlineKeyboardButton(
                    text="◀️",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="ai_seasons",
                        page=current_page - 1,
                        back_to=back_to,
                    ).pack(),
                )
            )
        nav_row.append(
            InlineKeyboardButton(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="ai_seasons",
                    page=current_page,
                    back_to=back_to,
                ).pack(),
            )
        )
        if current_page < total_pages:
            nav_row.append(
                InlineKeyboardButton(
                    text="▶️",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="ai_seasons",
                        page=current_page + 1,
                        back_to=back_to,
                    ).pack(),
                )
            )
        buttons.append(nav_row)

    # Bottom row: [ ⬅️ В карточку игрока ] | [ 🏠 Главное меню ]
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ В карточку игрока",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="card",
                back_to=back_to,
            ).pack(),
        ),
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="menu",
                back_to=back_to,
            ).pack(),
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)



def get_seasons_paginator_kb(
    player_id: int,
    seasons: Sequence[PlayerSeasonSummaryDTO],
    page: int = 1,
    page_size: int = 8,
    back_to: str = "",
) -> InlineKeyboardMarkup:
    """Build a paginated grid keyboard for browsing career seasons."""
    total_seasons = len(seasons)
    total_pages = max(1, (total_seasons + page_size - 1) // page_size)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_seasons = seasons[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []

    # Grid of seasons (2 buttons per row for clear labels)
    grid_row: list[InlineKeyboardButton] = []
    for s in page_seasons:
        button_text = f"{s.season_id} ({s.team_abbreviation})"
        grid_row.append(
            InlineKeyboardButton(
                text=button_text,
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="season_detail",
                    sub_key=s.season_id,
                    page=current_page,
                    back_to=back_to,
                ).pack()
            )
        )
        if len(grid_row) == 2:
            buttons.append(grid_row)
            grid_row = []

    if grid_row:
        buttons.append(grid_row)

    # Pagination navigation row (only if more than 1 page)
    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if current_page > 1:
            nav_row.append(
                InlineKeyboardButton(
                    text="◀️ Пред.",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="seasons",
                        page=current_page - 1,
                        back_to=back_to,
                    ).pack()
                )
            )
        nav_row.append(
            InlineKeyboardButton(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data=PlayerNavCallback(
                    player_id=player_id,
                    action="seasons",
                    page=current_page,
                    back_to=back_to,
                ).pack()
            )
        )
        if current_page < total_pages:
            nav_row.append(
                InlineKeyboardButton(
                    text="След. ▶️",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="seasons",
                        page=current_page + 1,
                        back_to=back_to,
                    ).pack()
                )
            )
        buttons.append(nav_row)

    # Return to main player card
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад в карточку игрока",
            callback_data=PlayerNavCallback(
                player_id=player_id,
                action="card",
                back_to=back_to,
            ).pack()
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_back_to_card_kb(player_id: int, back_to: str = "") -> InlineKeyboardMarkup:
    """Build a simple back button returning to the main player card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    ).pack()
                )
            ]
        ]
    )


def get_gamelog_kb(
    player_id: int,
    season_type: str = "Regular Season",
    back_to: str = "",
) -> InlineKeyboardMarkup:
    """Build keyboard for Game Log screen with Regular / Playoffs toggle."""
    is_playoffs = "playoff" in season_type.lower()

    reg_text = "🔹 Регулярка" if not is_playoffs else "🏀 Регулярный чемпионат"
    po_text = "🔹 Плей-офф" if is_playoffs else "🏆 Плей-офф"

    reg_cb = PlayerNavCallback(
        player_id=player_id,
        action="gamelog",
        sub_key="regular",
        back_to=back_to,
    ).pack()

    po_cb = PlayerNavCallback(
        player_id=player_id,
        action="gamelog",
        sub_key="playoffs",
        back_to=back_to,
    ).pack()

    pre_cb = PlayerNavCallback(
        player_id=player_id, action="gamelog", sub_key="preseason", back_to=back_to,
    ).pack()

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=reg_text, callback_data=reg_cb),
                InlineKeyboardButton(text=po_text, callback_data=po_cb),
            ],
            [InlineKeyboardButton(
                text="🔹 Предсезонка" if season_type == "Pre Season" else "⚡ Предсезонка",
                callback_data=pre_cb,
            )],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=PlayerNavCallback(
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    ).pack()
                )
            ],
        ]
    )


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
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=CompareNavCallback(action="cancel", p1=player1_id).pack(),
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
            InlineKeyboardButton(
                text=btn_text,
                callback_data=CompareNavCallback(action="pick", p1=player1_id, p2=c_id).pack(),
            )
        ])
    rows.append([
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=CompareNavCallback(action="cancel", p1=player1_id).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_compare_mode_kb(player1_id: int, player2_id: int) -> InlineKeyboardMarkup:
    """Build mode selection keyboard after confirming second player."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🏆 За всю карьеру",
                    callback_data=CompareNavCallback(
                        action="career", p1=player1_id, p2=player2_id, mode="career"
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="🗓 По сезонам",
                    callback_data=CompareNavCallback(
                        action="season", p1=player1_id, p2=player2_id, mode="season"
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=CompareNavCallback(action="cancel", p1=player1_id).pack(),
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
        mode_btn = InlineKeyboardButton(
            text="🗓 Сравнить по сезонам",
            callback_data=CompareNavCallback(
                action="season", p1=player1_id, p2=player2_id, mode="season"
            ).pack(),
        )
    else:
        mode_btn = InlineKeyboardButton(
            text="🏆 Сравнить за всю карьеру",
            callback_data=CompareNavCallback(
                action="career", p1=player1_id, p2=player2_id, mode="career"
            ).pack(),
        )

    from bot.keyboards.glossary import GlossaryNavCallback
    from bot.presentation.compare_context import pack_context
    context = pack_context(player1_id, player2_id, current_mode, season1, season2)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [mode_btn],
            [InlineKeyboardButton(text="💡 Что означают метрики?",
                callback_data=GlossaryNavCallback(action='list', back_to=context).pack())],
            [
                InlineKeyboardButton(
                    text="🔄 Сменить второго игрока",
                    callback_data=CompareNavCallback(action="retry", p1=player1_id, p2=player2_id).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в карточку первого игрока",
                    callback_data=PlayerNavCallback(player_id=player1_id, action="card").pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data=PlayerNavCallback(player_id=player1_id, action="menu").pack(),
                )
            ],
        ]
    )



def get_season_detail_kb(player_id, season, page=1, total_pages=1, back_to=""):
    rows=[]
    if total_pages > 1:
        controls=[]
        for label,target in (("◀️",page-1),("▶️",page+1)):
            if 1<=target<=total_pages:
                controls.append(InlineKeyboardButton(text=label,callback_data=PlayerNavCallback(
                    player_id=player_id,action="season_detail",sub_key=season,page=target,back_to=back_to).pack()))
        rows.append(controls)
    rows.append([InlineKeyboardButton(text="💡 Что означают метрики?",callback_data="glossary:hub:"+f"s.{player_id}.{season[:4]}.{page}")])
    rows.append([InlineKeyboardButton(text="⬅️ К сезонам игрока",callback_data=PlayerNavCallback(
        player_id=player_id,action="seasons",back_to=back_to).pack())])
    rows.extend(get_back_to_card_kb(player_id,back_to=back_to).inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)
