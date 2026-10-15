"""Keyboard builders and typed CallbackData for player card navigation."""
from bot.keyboards.markup_cache import cache_markup, make_button
from bot.keyboards.callback_cache import pack_callback
from typing import Any, Optional, Sequence

from bot.keyboards.callback_cache import CachedCallbackData as CallbackData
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


@cache_markup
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
            make_button(
                text="📊 Текущий сезон",
                callback_data=pack_callback(PlayerNavCallback,
                    player_id=player_id,
                    action="current",
                    back_to=back_to,
                )
            )
        )
    row_1.append(
        make_button(
            text="🏆 Карьера",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="career",
                back_to=back_to,
            )
        )
    )
    buttons.append(row_1)
    # Row 2: Seasons List and Game Log
    season_buttons = [
        make_button(
            text="🗓 Сезоны",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="seasons",
                page=1,
                back_to=back_to,
            )
        ),
    ]
    if is_active is not False:
        season_buttons.append(make_button(
            text="📅 Game Log",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="gamelog",
                back_to=back_to,
            )
        ))
    buttons.append(season_buttons)

    # Pilot release exposes historical statistics; AI is outside its scope.
    buttons.append([
        make_button(
            text="📈 Advanced Stats",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="advanced",
                back_to=back_to,
            )
        ),
    ])

    # Row 4: Head-to-Head Comparison & Stats Glossary
    buttons.append([
        make_button(
            text="⚖️ Сравнить с другим игроком",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="compare",
                back_to=back_to,
            )
        )
    ])
    buttons.append([
        make_button(
            text="💡 Справка по статам",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="glossary",
                back_to=back_to,
            )
        )
    ])

    # Row 5: Navigation Back / Main Menu
    if back_to.startswith("pay_"):
        from bot.keyboards.team import TeamNavCallback
        _, team_id, page = back_to.split("_")
        back_btn = make_button(text="⬅️ В платежку команды", callback_data=pack_callback(TeamNavCallback,
            action="payroll", team_id=int(team_id), page=int(page)))
    elif back_to.startswith("tc"):
        from bot.keyboards.team import TeamNavCallback
        context = back_to[2:].split(".")
        team_id = int(context[0], 16)
        year = int(context[2])
        season = f"{year}-{(year+1)%100:02d}" if year else None
        back_btn = make_button(text="⬅️ К списку игроков команды",callback_data=pack_callback(TeamNavCallback,
            action="season_players" if context[1] == "s" else "roster", team_id=team_id,
            season=season, page=int(context[3]), origin_page=int(context[4])))
    elif back_to.startswith("troster_") or back_to.startswith("team_roster:"):
        from bot.keyboards.team import TeamNavCallback
        clean_back = back_to.replace(":", "_").replace("team_roster_", "troster_")
        parts = clean_back.split("_")
        team_id = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        if team_id == 0 and latest_team_id:
            team_id = latest_team_id
        conf = parts[2] if len(parts) > 2 else "East"
        back_btn = make_button(
            text="⬅️ В ростер команды",
            callback_data=pack_callback(TeamNavCallback,
                action="roster",
                team_id=team_id,
                conference=conf,
            ),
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
        back_btn = make_button(
            text="⬅️ В сборные All-NBA",
            callback_data=pack_callback(ArchiveNavCallback,
                action="all_nba",
                season_id=season_id,
                decade=decade,
            ),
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
        back_btn = make_button(
            text="⬅️ В All-Star Game",
            callback_data=pack_callback(ArchiveNavCallback,
                action="all_star",
                season_id=season_id,
                decade=decade,
            ),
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
        back_btn = make_button(
            text="⬅️ В сборную новичков",
            callback_data=pack_callback(ArchiveRookieCallback,
                season_id=season_id,
                decade=decade,
            ),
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
        back_btn = make_button(
            text="⬅️ В защитные сборные",
            callback_data=pack_callback(ArchiveDefensiveCallback,
                season_id=season_id,
                decade=decade,
            ),
        )
    elif back_to.startswith("ar"):
        from bot.keyboards.archive import ArchiveRosterCallback
        parts = back_to[2:].split(".")
        team_id, year, roster_page = int(parts[0], 16), int(parts[1]), int(parts[2])
        period = f"{year}-{(year + 1) % 100:02d}"
        back_btn = make_button(text=f"⬅️ В ростер сезона {period}",
            callback_data=pack_callback(ArchiveRosterCallback, team_id=team_id, season_id=period,
                decade=_resolve_decade_from_season(period), page=roster_page))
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
        back_btn = make_button(
            text=f"⬅️ В ростер сезона {season_id}",
            callback_data=pack_callback(ArchiveRosterCallback,
                team_id=team_id,
                season_id=season_id,
                decade=decade,
                page=1,
            ),
        )
    elif back_to.startswith("boxscore_"):
        from bot.keyboards.scoreboard import BoxScoreNavCallback
        parts = back_to.split("_")
        bs_game_id = parts[1] if len(parts) > 1 else ""
        bs_side = parts[2] if len(parts) > 2 else "home"
        bs_page = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 1
        back_btn = make_button(
            text="⬅️ В протокол матча",
            callback_data=pack_callback(BoxScoreNavCallback,
                game_id=bs_game_id,
                team_side=bs_side,
                page=bs_page,
            ),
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
        back_btn = make_button(
            text=f"⬅️ В драфт {season_id}",
            callback_data=pack_callback(ArchiveDraftCallback,
                season_id=season_id,
                round_num=round_num,
                page=page_num,
                decade=decade,
            ),
        )
    else:
        back_btn = make_button(
            text="⬅️ Назад к поиску",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="back_search",
                back_to=back_to,
            ),
        )

    buttons.append([
        back_btn,
        make_button(
            text="🏠 Главное меню",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="menu",
            ),
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_advanced_stats_kb(player_id: int, back_to: str = "") -> InlineKeyboardMarkup:
    """Build navigation keyboard for Advanced Stats screen including link to glossary."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_button(
                    text="💡 Справка по статам",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="glossary",
                        back_to=back_to,
                    ),
                )
            ],
            [
                make_button(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    ),
                )
            ],
        ]
    )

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
            make_button(
                text=button_text,
                callback_data=pack_callback(PlayerNavCallback,
                    player_id=player_id,
                    action="season_detail",
                    sub_key=s.season_id,
                    page=current_page,
                    back_to=back_to,
                )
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
                make_button(
                    text="◀️ Пред.",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="seasons",
                        page=current_page - 1,
                        back_to=back_to,
                    )
                )
            )
        nav_row.append(
            make_button(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data=pack_callback(PlayerNavCallback,
                    player_id=player_id,
                    action="seasons",
                    page=current_page,
                    back_to=back_to,
                )
            )
        )
        if current_page < total_pages:
            nav_row.append(
                make_button(
                    text="След. ▶️",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="seasons",
                        page=current_page + 1,
                        back_to=back_to,
                    )
                )
            )
        buttons.append(nav_row)

    # Return to main player card
    buttons.append([
        make_button(
            text="⬅️ Назад в карточку игрока",
            callback_data=pack_callback(PlayerNavCallback,
                player_id=player_id,
                action="card",
                back_to=back_to,
            )
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


@cache_markup
def get_back_to_card_kb(player_id: int, back_to: str = "") -> InlineKeyboardMarkup:
    """Build a simple back button returning to the main player card."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_button(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    )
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

    reg_cb = pack_callback(PlayerNavCallback,
        player_id=player_id,
        action="gamelog",
        sub_key="regular",
        back_to=back_to,
    )

    po_cb = pack_callback(PlayerNavCallback,
        player_id=player_id,
        action="gamelog",
        sub_key="playoffs",
        back_to=back_to,
    )

    pre_cb = pack_callback(PlayerNavCallback,
        player_id=player_id, action="gamelog", sub_key="preseason", back_to=back_to,
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                make_button(text=reg_text, callback_data=reg_cb),
                make_button(text=po_text, callback_data=po_cb),
            ],
            [make_button(
                text="🔹 Предсезонка" if season_type == "Pre Season" else "⚡ Предсезонка",
                callback_data=pre_cb,
            )],
            [
                make_button(
                    text="⬅️ Назад в карточку игрока",
                    callback_data=pack_callback(PlayerNavCallback,
                        player_id=player_id,
                        action="card",
                        back_to=back_to,
                    )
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

    from bot.keyboards.glossary import GlossaryNavCallback
    from bot.presentation.compare_context import pack_context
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



def get_season_detail_kb(player_id, season, page=1, total_pages=1, back_to=""):
    rows=[]
    if total_pages > 1:
        controls=[]
        for label,target in (("◀️",page-1),("▶️",page+1)):
            if 1<=target<=total_pages:
                controls.append(make_button(text=label,callback_data=pack_callback(PlayerNavCallback,
                    player_id=player_id,action="season_detail",sub_key=season,page=target,back_to=back_to)))
        rows.append(controls)
    from bot.presentation.season_sections import SECTION_TITLES
    if total_pages == 5:
        for target, title in enumerate(SECTION_TITLES, 1):
            rows.append([make_button(
                text=("• " if target == page else "") + title,
                callback_data=pack_callback(PlayerNavCallback, player_id=player_id,action="season_detail",
                    sub_key=season,page=target,back_to=back_to))])
    rows.append([make_button(text="💡 Что означают метрики?",callback_data="glossary:hub:"+f"s.{player_id}.{season[:4]}.{page}")])
    rows.append([make_button(text="⬅️ К сезонам игрока",callback_data=pack_callback(PlayerNavCallback,
        player_id=player_id,action="seasons",back_to=back_to))])
    rows.extend(get_back_to_card_kb(player_id,back_to=back_to).inline_keyboard)
    return InlineKeyboardMarkup(inline_keyboard=rows)
