from bot.keyboards.markup_cache import make_button
from bot.keyboards.callback_cache import pack_callback
from datetime import datetime, timedelta
from typing import Any, Optional
from bot.keyboards.callback_cache import CachedCallbackData as CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.teams.keyboards import TEAM_EMOJIS
from bot.schemas.scoreboard import GameScoreEntryDTO, ScoreboardDTO


class BoxScoreNavCallback(CallbackData, prefix="boxscore"):
    """Typed callback payload for box score navigation and pagination."""
    game_id: str
    team_side: str  # "home" | "away"
    page: int = 1
    snapshot_id: int = 0
    action: str = "page"
    date_str: str = ""

    @classmethod
    def unpack(cls, value: str):
        # Existing Telegram messages retain their original four-part payloads.
        if len(value.split(":")) == 4:
            value += ":0:page"
        if len(value.split(":")) == 6:
            value += ":"
        return super().unpack(value)


class ScoreboardNavCallback(CallbackData, prefix="sb_nav"):
    """Typed callback payload for scoreboard date navigation."""
    action: str  # "date", "refresh", "game", "game_refresh", "back"
    date_str: str  # "YYYY-MM-DD"
    game_id: Optional[str] = None


class ScoreboardTeamChoiceCallback(CallbackData, prefix="sb_team"):
    """Typed callback payload for jumping to a team from a scoreboard game."""
    team_id: int
    date_str: str


def get_scoreboard_kb(scoreboard: ScoreboardDTO) -> InlineKeyboardMarkup:
    """Build navigation keyboard for daily scoreboard."""
    cur_date_str = scoreboard.date_str
    try:
        y, m, d = map(int, cur_date_str.split("-"))
        dt = datetime(y, m, d)
        prev_date = (dt - timedelta(days=1)).strftime("%Y-%m-%d")
        next_date = (dt + timedelta(days=1)).strftime("%Y-%m-%d")
    except Exception:
        prev_date = cur_date_str
        next_date = cur_date_str

    keyboard: list[list[InlineKeyboardButton]] = []

    # 1. Date navigation row
    keyboard.append([
        make_button(
            text="◀️ Вчера",
            callback_data=pack_callback(ScoreboardNavCallback, action="date", date_str=prev_date),
        ),
        make_button(
            text="🔄 Обновить",
            callback_data=pack_callback(ScoreboardNavCallback, action="refresh", date_str=cur_date_str),
        ),
        make_button(
            text="Завтра ▶️",
            callback_data=pack_callback(ScoreboardNavCallback, action="date", date_str=next_date),
        ),
    ])

    # 2. Game selection rows
    for game in scoreboard.games:
        away_tri = (game.away_team_tri or "AWY")[:3].upper()
        home_tri = (game.home_team_tri or "HOM")[:3].upper()
        away_emoji = TEAM_EMOJIS.get(away_tri, "🏀")
        home_emoji = TEAM_EMOJIS.get(home_tri, "🏀")

        if game.away_score is not None and game.home_score is not None:
            btn_text = f"{away_emoji} {away_tri} {game.away_score} - {game.home_score} {home_tri} {home_emoji}"
        else:
            time_part = f" ({game.start_time_msk})" if game.start_time_msk else ""
            btn_text = f"{away_emoji} {away_tri} VS {home_tri} {home_emoji}{time_part}"

        keyboard.append([
            make_button(
                text=btn_text,
                callback_data=pack_callback(ScoreboardNavCallback,
                    action="game",
                    date_str=cur_date_str,
                    game_id=game.game_id,
                ),
            )
        ])

    # 3. Main menu row
    keyboard.append([
        make_button(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_game_detail_kb(game: GameScoreEntryDTO, date_str: str) -> InlineKeyboardMarkup:
    """Build keyboard for a selected game offering to open home/away team cards and box score."""
    away_tri = (game.away_team_tri or "AWY")[:3].upper()
    home_tri = (game.home_team_tri or "HOM")[:3].upper()
    away_emoji = TEAM_EMOJIS.get(away_tri, "🏀")
    home_emoji = TEAM_EMOJIS.get(home_tri, "🏀")

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [make_button(text="🔄 Обновить счёт", callback_data=pack_callback(ScoreboardNavCallback,
                action="game_refresh", date_str=date_str, game_id=game.game_id))],
            [
                make_button(
                    text="📊 Протокол матча (Box Score)",
                    callback_data=pack_callback(BoxScoreNavCallback,
                        game_id=game.game_id,
                        team_side="home",
                        page=1, date_str=date_str,
                    ),
                )
            ],
            [
                make_button(
                    text=f"{away_emoji} Карточка {game.away_team_name}",
                    callback_data=pack_callback(ScoreboardTeamChoiceCallback,
                        team_id=game.away_team_id,
                        date_str=date_str,
                    ),
                )
            ],
            [
                make_button(
                    text=f"{home_emoji} Карточка {game.home_team_name}",
                    callback_data=pack_callback(ScoreboardTeamChoiceCallback,
                        team_id=game.home_team_id,
                        date_str=date_str,
                    ),
                )
            ],
            [
                make_button(
                    text=f"⬅️ Матчи {date_str[8:10]}.{date_str[5:7]}",
                    callback_data=pack_callback(ScoreboardNavCallback,
                        action="date",
                        date_str=date_str,
                    ),
                )
            ],
        ]
    )


def get_box_score_kb(
    game_box: Any,
    current_side: str,
    current_page: int,
    total_pages: int,
    current_players: Optional[list[Any]] = None,
    date_str: Optional[str] = None,
) -> InlineKeyboardMarkup:
    """Build navigation keyboard for box score with team toggle, pagination, and player links."""
    from bot.players.keyboards import PlayerNavCallback

    game_id = getattr(game_box, "game_id", "")
    game_date = date_str or getattr(game_box, "game_date", "")
    snapshot_id = getattr(game_box, "snapshot_id", None) or 0

    home_tri = (getattr(getattr(game_box, "home_team", None), "team_tri", None) or "HOM")[:3].upper()
    away_tri = (getattr(getattr(game_box, "away_team", None), "team_tri", None) or "AWY")[:3].upper()

    keyboard: list[list[InlineKeyboardButton]] = []

    # Row 1: Team switcher
    if current_side == "home":
        home_text = f"🔹 {home_tri} (Хозяева)"
        away_text = f"{away_tri} (Гости)"
    else:
        home_text = f"{home_tri} (Хозяева)"
        away_text = f"🔹 {away_tri} (Гости)"

    keyboard.append([
        make_button(
            text=home_text,
            callback_data=pack_callback(BoxScoreNavCallback, game_id=game_id, team_side="home", page=1, snapshot_id=snapshot_id, date_str=game_date),
        ),
        make_button(
            text=away_text,
            callback_data=pack_callback(BoxScoreNavCallback, game_id=game_id, team_side="away", page=1, snapshot_id=snapshot_id, date_str=game_date),
        ),
    ])

    # Row 2: Paginator
    prev_page = max(1, current_page - 1)
    next_page = min(total_pages, current_page + 1)
    keyboard.append([
        make_button(
            text="◀️ Пред",
            callback_data=pack_callback(BoxScoreNavCallback, game_id=game_id, team_side=current_side, page=prev_page, snapshot_id=snapshot_id, date_str=game_date),
        ),
        make_button(
            text=f"🔄 {current_page}/{total_pages}",
            callback_data=pack_callback(BoxScoreNavCallback, game_id=game_id, team_side=current_side, page=current_page, action="refresh", date_str=game_date),
        ),
        make_button(
            text="След ▶️",
            callback_data=pack_callback(BoxScoreNavCallback, game_id=game_id, team_side=current_side, page=next_page, snapshot_id=snapshot_id, date_str=game_date),
        ),
    ])

    # Row 3: Player cards cross-linking (2 buttons per row)
    if current_players:
        player_row: list[InlineKeyboardButton] = []
        for p in current_players:
            p_id = getattr(p, "player_id", 0)
            if not p_id:
                continue
            p_name = getattr(p, "player_name", "Player")
            parts = p_name.strip().split()
            short = f"{parts[0][0]}.{parts[-1]}" if len(parts) > 1 else p_name[:10]

            btn = make_button(
                text=f"👤 {short}",
                callback_data=pack_callback(PlayerNavCallback,
                    action="card",
                    player_id=p_id,
                    back_to=f"boxscore_{game_id}_{current_side}_{current_page}",
                ),
            )
            player_row.append(btn)
            if len(player_row) == 2:
                keyboard.append(player_row)
                player_row = []
        if player_row:
            keyboard.append(player_row)

    # Row 4: Navigation Back / Main Menu
    keyboard.append([
        make_button(
            text="⬅️ В карточку матча",
            callback_data=pack_callback(ScoreboardNavCallback,
                action="game",
                date_str=game_date,
                game_id=game_id,
            ),
        ),
        make_button(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)

