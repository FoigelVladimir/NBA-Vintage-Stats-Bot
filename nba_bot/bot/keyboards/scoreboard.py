"""Keyboard builders and typed CallbackData for Scoreboard navigation."""
from datetime import datetime, timedelta
from typing import Optional
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.keyboards.team import TEAM_EMOJIS
from bot.schemas.scoreboard import GameScoreEntryDTO, ScoreboardDTO


class ScoreboardNavCallback(CallbackData, prefix="sb_nav"):
    """Typed callback payload for scoreboard date navigation."""
    action: str  # "date", "refresh", "game", "back"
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
        InlineKeyboardButton(
            text="◀️ Вчера",
            callback_data=ScoreboardNavCallback(action="date", date_str=prev_date).pack(),
        ),
        InlineKeyboardButton(
            text="🔄 Обновить",
            callback_data=ScoreboardNavCallback(action="refresh", date_str=cur_date_str).pack(),
        ),
        InlineKeyboardButton(
            text="Завтра ▶️",
            callback_data=ScoreboardNavCallback(action="date", date_str=next_date).pack(),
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
            btn_text = f"{away_emoji} {away_tri} vs {home_tri} {home_emoji}{time_part}"

        keyboard.append([
            InlineKeyboardButton(
                text=btn_text,
                callback_data=ScoreboardNavCallback(
                    action="game",
                    date_str=cur_date_str,
                    game_id=game.game_id,
                ).pack(),
            )
        ])

    # 3. Main menu row
    keyboard.append([
        InlineKeyboardButton(
            text="🏠 Главное меню",
            callback_data="nav:main_menu",
        )
    ])

    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_game_detail_kb(game: GameScoreEntryDTO, date_str: str) -> InlineKeyboardMarkup:
    """Build keyboard for a selected game offering to open home/away team cards."""
    away_tri = (game.away_team_tri or "AWY")[:3].upper()
    home_tri = (game.home_team_tri or "HOM")[:3].upper()
    away_emoji = TEAM_EMOJIS.get(away_tri, "🏀")
    home_emoji = TEAM_EMOJIS.get(home_tri, "🏀")

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{away_emoji} Карточка {game.away_team_name}",
                    callback_data=ScoreboardTeamChoiceCallback(
                        team_id=game.away_team_id,
                        date_str=date_str,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"{home_emoji} Карточка {game.home_team_name}",
                    callback_data=ScoreboardTeamChoiceCallback(
                        team_id=game.home_team_id,
                        date_str=date_str,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад к табло",
                    callback_data=ScoreboardNavCallback(
                        action="refresh",
                        date_str=date_str,
                    ).pack(),
                )
            ],
        ]
    )
