"""Keyboards and CallbackData for the Historical Seasons Archive Hub."""
from typing import Any, Optional, Sequence
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.schemas.archive import (
    AllDefensiveTeamDTO,
    AllNBATeamDTO,
    AllRookieTeamDTO,
    AllStarGameSummaryDTO,
    PlayoffsSeriesEntryDTO,
    SeasonArchiveDTO,
    SeasonDraftDTO,
)



class ArchiveDraftCallback(CallbackData, prefix="arch_draft"):
    """Typed callback payload for NBA Draft navigation."""
    season_id: str
    round_num: int = 1
    page: int = 1
    decade: str = "2020s"



class ArchiveNavCallback(CallbackData, prefix="arch"):
    """Typed callback payload for Historical Archive navigation."""
    action: str  # "menu", "decade", "season", "all_nba", "all_star", "standings", "playoffs", "all_rookie", "all_defensive"
    decade: Optional[str] = None  # e.g. "1990s", "2020s"
    season_id: Optional[str] = None  # e.g. "1995-96"


class ArchiveStandingsCallback(CallbackData, prefix="arch_stnd"):
    """Typed callback payload for historical standings navigation with conference pagination."""
    season_id: str
    conf: str = "East"  # "East" | "West" | "default"
    decade: str = "2020s"


class ArchivePlayoffsCallback(CallbackData, prefix="arch_po"):
    """Typed callback payload for playoffs bracket rounds navigation."""
    season_id: str
    round_filter: str = "finals"  # "round1", "semis", "conf_finals", "finals"
    decade: str = "2020s"


class ArchiveRookieCallback(CallbackData, prefix="arch_rook"):
    """Typed callback payload for All-Rookie team view."""
    season_id: str
    decade: str = "1990s"


class ArchiveDefensiveCallback(CallbackData, prefix="arch_def"):
    """Typed callback payload for All-Defensive teams view."""
    season_id: str
    decade: str = "1990s"


class ArchiveRatingsCallback(CallbackData, prefix="arch_rtg"):
    """Typed callback payload for league offensive and defensive ratings leaderboards in archive."""
    season_id: str
    metric: str = "ortg"  # "ortg" | "drtg"
    page: int = 1
    decade: str = "2020s"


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
                callback_data="nav:main_menu",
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


class ArchiveRosterCallback(CallbackData, prefix="arch_roster"):
    """Typed callback payload for viewing historical team roster."""
    team_id: int
    season_id: str  # e.g. "1995-96"
    decade: str = "1990s"
    page: int = 1


def _format_team_short_label(team_name: str) -> str:
    """Extract recognizable short franchise nickname."""
    if not team_name:
        return ""
    if "SuperSonics" in team_name:
        return "Sonics"
    if "Trail Blazers" in team_name:
        return "Blazers"
    return team_name.split()[-1]


def get_season_card_kb(
    season_id: str,
    decade: str = "2020s",
    champ_team_id: Optional[int] = None,
    champ_name: Optional[str] = None,
    runner_up_team_id: Optional[int] = None,
    runner_up_name: Optional[str] = None,
) -> InlineKeyboardMarkup:
    """Build action keyboard for a single historical season card."""
    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    # Guard for active / in-progress seasons (2026-27 and later)
    if start_year >= 2026:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="📊 Таблица регулярки",
                        callback_data=ArchiveStandingsCallback(
                            season_id=season_id,
                            conf="default",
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

    buttons: list[list[InlineKeyboardButton]] = []
    
    # Historical Roster buttons for Champion & Runner-up
    roster_buttons: list[InlineKeyboardButton] = []
    year_suffix = season_id.split("-")[1] if "-" in season_id else season_id[-2:]
    
    if champ_team_id and champ_name:
        c_short = _format_team_short_label(champ_name)
        roster_buttons.append(
            InlineKeyboardButton(
                text=f"🏆 Состав чемпионов ({c_short} '{year_suffix})",
                callback_data=ArchiveRosterCallback(
                    team_id=champ_team_id,
                    season_id=season_id,
                    decade=decade,
                    page=1,
                ).pack(),
            )
        )
    if runner_up_team_id and runner_up_name:
        r_short = _format_team_short_label(runner_up_name)
        roster_buttons.append(
            InlineKeyboardButton(
                text=f"🥈 Состав финалистов ({r_short} '{year_suffix})",
                callback_data=ArchiveRosterCallback(
                    team_id=runner_up_team_id,
                    season_id=season_id,
                    decade=decade,
                    page=1,
                ).pack(),
            )
        )
    
    if len(roster_buttons) == 2:
        # Side-by-side or stacked: prompt states [ 🏆 Состав чемпионов (Bulls '96) ] | [ 🥈 Состав финалистов (Sonics '96) ]
        buttons.append(roster_buttons)
    elif len(roster_buttons) == 1:
        buttons.append(roster_buttons)

    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    # Row 1: All-NBA & All-Defensive (start_year >= 1968)
    row_1: list[InlineKeyboardButton] = [
        InlineKeyboardButton(
            text="🎖 All-NBA",
            callback_data=ArchiveNavCallback(
                action="all_nba",
                season_id=season_id,
                decade=decade,
            ).pack(),
        )
    ]
    if start_year >= 1968:
        row_1.append(
            InlineKeyboardButton(
                text="🛡 All-Defensive",
                callback_data=ArchiveDefensiveCallback(
                    season_id=season_id,
                    decade=decade,
                ).pack(),
            )
        )
    buttons.append(row_1)

    # Row 2: All-Rookie (start_year >= 1962) & Standings
    row_2: list[InlineKeyboardButton] = []
    if start_year >= 1962:
        row_2.append(
            InlineKeyboardButton(
                text="👶 All-Rookie",
                callback_data=ArchiveRookieCallback(
                    season_id=season_id,
                    decade=decade,
                ).pack(),
            )
        )
    row_2.append(
        InlineKeyboardButton(
            text="📊 Таблица регулярки",
            callback_data=ArchiveStandingsCallback(
                season_id=season_id,
                conf="default",
                decade=decade,
            ).pack(),
        )
    )
    buttons.append(row_2)

    # Row 3: Playoffs & All-Star Game (start_year >= 1950)
    row_3: list[InlineKeyboardButton] = [
        InlineKeyboardButton(
            text="🏆 Сетка плей-офф",
            callback_data=ArchivePlayoffsCallback(
                season_id=season_id,
                round_filter="finals",
                decade=decade,
            ).pack(),
        )
    ]
    if start_year >= 1950:
        row_3.append(
            InlineKeyboardButton(
                text="⭐ All-Star Game",
                callback_data=ArchiveNavCallback(
                    action="all_star",
                    season_id=season_id,
                    decade=decade,
                ).pack(),
            )
        )
    buttons.append(row_3)

    # Row 4: Draft History Hub (Sprint 7.2)
    buttons.append([
        InlineKeyboardButton(
            text="🎓 Драфт года",
            callback_data=ArchiveDraftCallback(
                season_id=season_id,
                round_num=1,
                page=1,
                decade=decade,
            ).pack(),
        )
    ])

    # Row 5: League Ratings (ORTG/DRTG)
    buttons.append([
        InlineKeyboardButton(
            text="📈 Рейтинги лиги (ORTG/DRTG)",
            callback_data=ArchiveRatingsCallback(
                season_id=season_id,
                metric="ortg",
                page=1,
                decade=decade,
            ).pack(),
        )
    ])

    # Navigation row
    buttons.append([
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
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


get_archive_season_kb = get_season_card_kb


def get_archive_roster_kb(
    team_id: int,
    season_id: str,
    players: Sequence[Any],
    decade: str = "1990s",
    page: int = 1,
    page_size: int = 8,
) -> InlineKeyboardMarkup:
    """Build interactive paginated keyboard for historical team roster with player links."""
    from bot.keyboards.player import PlayerNavCallback

    clean_season = season_id.replace("-", "_")
    total_players = len(players)
    total_pages = max(1, (total_players + page_size - 1) // page_size)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * page_size
    end_idx = start_idx + page_size
    page_players = players[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    for p in page_players:
        p_id = getattr(p, "player_id", getattr(p, "id", 0))
        p_name = getattr(p, "full_name", getattr(p, "name", "Игрок"))
        p_pos = getattr(p, "position", "")
        btn_text = f"👤 {p_name} ({p_pos})" if p_pos else f"👤 {p_name}"
        current_row.append(
            InlineKeyboardButton(
                text=btn_text,
                callback_data=PlayerNavCallback(
                    player_id=p_id,
                    action="card",
                    back_to=f"hist_roster_{team_id}_{clean_season}",
                ).pack(),
            )
        )
        if len(current_row) == 2:
            buttons.append(current_row)
            current_row = []

    if current_row:
        buttons.append(current_row)

    # Pagination buttons if needed
    if total_pages > 1:
        pag_row: list[InlineKeyboardButton] = []
        if current_page > 1:
            pag_row.append(
                InlineKeyboardButton(
                    text="◀️ Пред.",
                    callback_data=ArchiveRosterCallback(
                        team_id=team_id,
                        season_id=season_id,
                        decade=decade,
                        page=current_page - 1,
                    ).pack(),
                )
            )
        pag_row.append(
            InlineKeyboardButton(
                text=f"Стр. {current_page}/{total_pages}",
                callback_data=ArchiveRosterCallback(
                    team_id=team_id,
                    season_id=season_id,
                    decade=decade,
                    page=current_page,
                ).pack(),
            )
        )
        if current_page < total_pages:
            pag_row.append(
                InlineKeyboardButton(
                    text="След. ▶️",
                    callback_data=ArchiveRosterCallback(
                        team_id=team_id,
                        season_id=season_id,
                        decade=decade,
                        page=current_page + 1,
                    ).pack(),
                )
            )
        buttons.append(pag_row)

    # Navigation back row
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
        team_emoji = "🥇" if team.team_number == 1 else ("🥈" if team.team_number == 2 else "🥉")
        for p in team.players:
            # Strictly filter out any mock dummy players
            if "all-nba" in p.full_name.lower():
                continue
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


def get_all_star_kb(
    season_id: str,
    decade: str,
    summary: Optional[AllStarGameSummaryDTO] = None,
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for All-Star Game summary screen with interactive participant cards."""
    from bot.keyboards.player import PlayerNavCallback

    clean_season = season_id.replace("-", "_")
    clean_decade = decade.replace(" ", "")
    buttons: list[list[InlineKeyboardButton]] = []

    player_buttons: list[InlineKeyboardButton] = []
    if summary and summary.rosters and getattr(summary, "status", "played") == "played":
        for conf_name, roster in summary.rosters.items():
            if hasattr(roster, "all_players"):
                player_list = roster.all_players
            elif hasattr(roster, "starters"):
                player_list = (
                    (roster.starters or [])
                    + (roster.reserves or [])
                    + (getattr(roster, "injury_replacements", None) or [])
                )
            elif isinstance(roster, list):
                player_list = roster
            else:
                player_list = []

            for p in player_list:
                p_id = getattr(p, "player_id", 0)
                p_name = getattr(p, "full_name", "")
                if not p_name or "all-star" in p_name.lower():
                    continue
                player_buttons.append(
                    InlineKeyboardButton(
                        text=f"⭐ {p_name}",
                        callback_data=PlayerNavCallback(
                            player_id=p_id,
                            action="card",
                            back_to=f"allstar_{clean_season}_{clean_decade}",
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


def get_all_rookie_kb(
    season_id: str,
    rookie_team: Optional[AllRookieTeamDTO],
    decade: str = "1990s",
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for All-Rookie 1st team with player profile buttons."""
    from bot.keyboards.player import PlayerNavCallback

    clean_season = season_id.replace("-", "_")
    clean_decade = decade.replace(" ", "")
    buttons: list[list[InlineKeyboardButton]] = []

    player_buttons: list[InlineKeyboardButton] = []
    if rookie_team and rookie_team.players:
        for p in rookie_team.players:
            if not p.full_name:
                continue
            player_buttons.append(
                InlineKeyboardButton(
                    text=f"👶 {p.full_name}",
                    callback_data=PlayerNavCallback(
                        player_id=p.player_id,
                        action="card",
                        back_to=f"allrookie_{clean_season}_{clean_decade}",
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


def get_all_defensive_kb(
    season_id: str,
    def_team: Optional[AllDefensiveTeamDTO],
    decade: str = "1990s",
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for All-Defensive 1st & 2nd teams with separated player buttons."""
    from bot.keyboards.player import PlayerNavCallback

    clean_season = season_id.replace("-", "_")
    clean_decade = decade.replace(" ", "")
    buttons: list[list[InlineKeyboardButton]] = []

    if def_team:
        # 1st Team
        first_buttons: list[InlineKeyboardButton] = []
        for p in def_team.first_team:
            if not p.full_name:
                continue
            first_buttons.append(
                InlineKeyboardButton(
                    text=f"🥇 {p.full_name}",
                    callback_data=PlayerNavCallback(
                        player_id=p.player_id,
                        action="card",
                        back_to=f"alldef_{clean_season}_{clean_decade}",
                    ).pack(),
                )
            )
            if len(first_buttons) == 2:
                buttons.append(first_buttons)
                first_buttons = []
        if first_buttons:
            buttons.append(first_buttons)

        # 2nd Team
        second_buttons: list[InlineKeyboardButton] = []
        for p in def_team.second_team:
            if not p.full_name:
                continue
            second_buttons.append(
                InlineKeyboardButton(
                    text=f"🥈 {p.full_name}",
                    callback_data=PlayerNavCallback(
                        player_id=p.player_id,
                        action="card",
                        back_to=f"alldef_{clean_season}_{clean_decade}",
                    ).pack(),
                )
            )
            if len(second_buttons) == 2:
                buttons.append(second_buttons)
                second_buttons = []
        if second_buttons:
            buttons.append(second_buttons)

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


def get_archive_standings_kb(
    season_id: str,
    conf: str = "East",
    decade: str = "2020s",
    east_count: int = 15,
    west_count: int = 15,
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for historical standings with East/West conference switcher."""
    east_btn_text = f"🔹 Восток (1-{east_count})" if conf == "East" else f"Восток (1-{east_count})"
    west_btn_text = f"🔸 Запад (1-{west_count})" if conf == "West" else f"Запад (1-{west_count})"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=east_btn_text,
                    callback_data=ArchiveStandingsCallback(
                        season_id=season_id,
                        conf="East",
                        decade=decade,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text=west_btn_text,
                    callback_data=ArchiveStandingsCallback(
                        season_id=season_id,
                        conf="West",
                        decade=decade,
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text=f"⬅️ В карточку сезона {season_id}",
                    callback_data=ArchiveNavCallback(
                        action="season",
                        decade=decade,
                        season_id=season_id,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="🏠 Главное меню",
                    callback_data="arch_main_menu",
                )
            ],
        ]
    )


def get_archive_playoffs_kb(
    season_id: str,
    current_round: str = "finals",
    decade: str = "2020s",
    all_season_series: Optional[list[PlayoffsSeriesEntryDTO]] = None,
    *,
    round_filter: Optional[str] = None,
    available_rounds: Optional[list[str]] = None,
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for playoffs bracket rounds, dynamically adapting to era."""
    try:
        start_year = int(season_id.split("-")[0]) if "-" in season_id else int(season_id[:4])
    except Exception:
        start_year = 2000

    active_round = round_filter if round_filter is not None else current_round

    if available_rounds is None:
        if start_year >= 1983:
            # Modern era (16 teams format): always strictly 4 rounds
            available_rounds = ["round1", "semis", "conf_finals", "finals"]
        elif all_season_series:
            # Early era: compute available stages from all authentic season series
            avail = []
            has_r1 = any(any(k in s.round_name.lower() for k in ("r1", "round 1", "round1", "1-й раунд", "1st")) for s in all_season_series)
            has_semis = any(any(k in s.round_name.lower() for k in ("sem", "semi", "1/2", "cs", "2nd", "полуфинал")) for s in all_season_series)
            has_cf = any(any(k in s.round_name.lower() for k in ("conf f", "ecf", "wcf", "cf", "conf final", "edf", "wdf", "division final", "df", "дифинал", "финал конф", "финалы конф", "финалы дивизион")) and not any(k in s.round_name.lower() for k in ("semi", "1/2", "cs")) for s in all_season_series)
            has_finals = any(any(k in s.round_name.lower() for k in ("final", "финал")) and not any(k in s.round_name.lower() for k in ("ecf", "wcf", "conf", "конф", "semi", "1/2", "cs", "edf", "wdf", "division", "дивизион", "дифинал")) for s in all_season_series)

            if has_r1:
                avail.append("round1")
            if has_semis:
                avail.append("semis")
            if has_cf:
                avail.append("conf_finals")
            if has_finals:
                avail.append("finals")
            available_rounds = avail if avail else ["semis", "conf_finals", "finals"]
        else:
            # Default pre-1983 regulations
            if start_year < 1974:
                available_rounds = ["semis", "conf_finals", "finals"]
            else:
                available_rounds = ["round1", "semis", "conf_finals", "finals"]

    avail_set = set(available_rounds)
    round_buttons: list[InlineKeyboardButton] = []

    if "round1" in avail_set:
        r1_text = "🔹 1-й раунд" if active_round == "round1" else "1-й раунд"
        round_buttons.append(
            InlineKeyboardButton(
                text=r1_text,
                callback_data=ArchivePlayoffsCallback(
                    season_id=season_id,
                    round_filter="round1",
                    decade=decade,
                ).pack(),
            )
        )

    if "semis" in avail_set:
        semis_lbl = "1/2 Дивизиона" if start_year < 1970 else "1/2 Конференций"
        semis_text = f"🔹 {semis_lbl}" if active_round == "semis" else semis_lbl
        round_buttons.append(
            InlineKeyboardButton(
                text=semis_text,
                callback_data=ArchivePlayoffsCallback(
                    season_id=season_id,
                    round_filter="semis",
                    decade=decade,
                ).pack(),
            )
        )

    if "conf_finals" in avail_set:
        cf_lbl = "Финалы Дивизионов" if start_year < 1970 else "Финалы Конференций"
        cf_text = f"🔹 {cf_lbl}" if active_round == "conf_finals" else cf_lbl
        round_buttons.append(
            InlineKeyboardButton(
                text=cf_text,
                callback_data=ArchivePlayoffsCallback(
                    season_id=season_id,
                    round_filter="conf_finals",
                    decade=decade,
                ).pack(),
            )
        )

    if "finals" in avail_set:
        fin_text = "🔹 🏆 Финал NBA" if active_round == "finals" else "🏆 Финал NBA"
        round_buttons.append(
            InlineKeyboardButton(
                text=fin_text,
                callback_data=ArchivePlayoffsCallback(
                    season_id=season_id,
                    round_filter="finals",
                    decade=decade,
                ).pack(),
            )
        )

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(round_buttons), 2):
        rows.append(round_buttons[i : i + 2])

    rows.append([
        InlineKeyboardButton(
            text=f"⬅️ В карточку сезона {season_id}",
            callback_data=ArchiveNavCallback(
                action="season",
                decade=decade,
                season_id=season_id,
            ).pack(),
        )
    ])
    rows.append([
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="arch_main_menu",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_archive_draft_kb(
    season_id: str,
    draft: SeasonDraftDTO,
    round_num: int = 1,
    page: int = 1,
    decade: str = "2020s",
    per_page: int = 10,
) -> InlineKeyboardMarkup:
    """Build interactive navigation keyboard for Draft History Hub with round toggles, pagination, and player cards."""
    from bot.keyboards.player import PlayerNavCallback

    round_picks = [p for p in draft.picks if p.round_num == round_num]
    total_pages = max(1, (len(round_picks) + per_page - 1) // per_page)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    end_idx = start_idx + per_page
    page_picks = round_picks[start_idx:end_idx]

    buttons: list[list[InlineKeyboardButton]] = []

    # Row 1: Round switches
    r1_btn = InlineKeyboardButton(
        text="🔹 Раунд 1" if round_num == 1 else "Раунд 1",
        callback_data="arch_noop" if round_num == 1 else ArchiveDraftCallback(
            season_id=season_id, round_num=1, page=1, decade=decade
        ).pack(),
    )
    r2_btn = InlineKeyboardButton(
        text="🔹 Раунд 2" if round_num == 2 else "Раунд 2",
        callback_data="arch_noop" if round_num == 2 else ArchiveDraftCallback(
            season_id=season_id, round_num=2, page=1, decade=decade
        ).pack(),
    )
    buttons.append([r1_btn, r2_btn])

    # Row 2: Pagination (10 picks per page)
    prev_cb = ArchiveDraftCallback(
        season_id=season_id, round_num=round_num, page=current_page - 1, decade=decade
    ).pack() if current_page > 1 else "arch_noop"

    next_cb = ArchiveDraftCallback(
        season_id=season_id, round_num=round_num, page=current_page + 1, decade=decade
    ).pack() if current_page < total_pages else "arch_noop"

    buttons.append([
        InlineKeyboardButton(text="◀️ Пред", callback_data=prev_cb),
        InlineKeyboardButton(text=f"Стр. {current_page}/{total_pages}", callback_data="arch_noop"),
        InlineKeyboardButton(text="След ▶️", callback_data=next_cb),
    ])

    # Row 3: Player profile buttons
    player_buttons: list[InlineKeyboardButton] = []
    clean_season = season_id.replace("-", "_")
    for p in page_picks:
        if not p.player_id or not p.player_name:
            continue
        player_buttons.append(
            InlineKeyboardButton(
                text=f"🎓 {p.player_name}",
                callback_data=PlayerNavCallback(
                    action="card",
                    player_id=p.player_id,
                    back_to=f"draft_{clean_season}_{round_num}_{current_page}",
                ).pack(),
            )
        )
        if len(player_buttons) == 2:
            buttons.append(player_buttons)
            player_buttons = []
    if player_buttons:
        buttons.append(player_buttons)

    # Row 4: Navigation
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


def get_archive_ratings_kb(
    season_id: str,
    decade: str = "2020s",
    metric: str = "ortg",
    page: int = 1,
    total_pages: int = 3,
) -> InlineKeyboardMarkup:
    """Build keyboard for league team ratings in historical archive."""
    ortg_text = "🔹 🎯 Атака (ORTG)" if metric == "ortg" else "🎯 Атака (ORTG)"
    drtg_text = "🔹 🛡 Защита (DRTG)" if metric == "drtg" else "🛡 Защита (DRTG)"

    tabs_row = [
        InlineKeyboardButton(
            text=ortg_text,
            callback_data=ArchiveRatingsCallback(
                season_id=season_id, metric="ortg", page=1, decade=decade
            ).pack(),
        ),
        InlineKeyboardButton(
            text=drtg_text,
            callback_data=ArchiveRatingsCallback(
                season_id=season_id, metric="drtg", page=1, decade=decade
            ).pack(),
        ),
    ]

    buttons = [tabs_row]

    if total_pages > 1:
        prev_cb = (
            ArchiveRatingsCallback(
                season_id=season_id, metric=metric, page=page - 1, decade=decade
            ).pack()
            if page > 1
            else "noop"
        )
        next_cb = (
            ArchiveRatingsCallback(
                season_id=season_id, metric=metric, page=page + 1, decade=decade
            ).pack()
            if page < total_pages
            else "noop"
        )
        pag_row = [
            InlineKeyboardButton(text="◀️ Пред", callback_data=prev_cb),
            InlineKeyboardButton(text=f"Стр. {page}/{total_pages}", callback_data="noop"),
            InlineKeyboardButton(text="След ▶️", callback_data=next_cb),
        ]
        buttons.append(pag_row)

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

