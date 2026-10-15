"""Deterministic session flows using current production CallbackData contracts."""
import random
from dataclasses import dataclass
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.types import Update
from bot.keyboards.archive import ArchiveNavCallback, ArchiveStandingsCallback
from bot.keyboards.player import CompareNavCallback, PlayerNavCallback
from bot.keyboards.scoreboard import BoxScoreNavCallback, ScoreboardNavCallback
from bot.keyboards.team import TeamNavCallback


@dataclass(frozen=True)
class Action:
    group: str
    callback: bool
    payload: str
    expected: str = ""


def flows(rng: random.Random, board_date: str, game_id: str) -> list[Action]:
    group = rng.choices(
        ["search_card", "player_stats", "team", "archive", "compare", "scoreboard", "finance"],
        weights=[25, 20, 15, 15, 10, 10, 5],
    )[0]
    player = rng.choice([2544, 201939])
    card = Action(group, True, f"player_{player}")
    def nav(action, sub_key=""):
        return Action(group, True, PlayerNavCallback(player_id=player, action=action, sub_key=sub_key).pack())
    if group == "search_card":
        return [Action(group, False, "Леброн" if player == 2544 else "Curry",
                       PlayerNavCallback(player_id=player, action="card").pack()), card, nav("career"), nav("seasons")]
    if group == "player_stats":
        return [card, nav("season_detail", "2015-16"), nav("advanced", "2015-16"), nav("gamelog")]
    if group == "team":
        team = rng.choice([1610612747, 1610612738, 1610612744])
        return [Action(group, True, TeamNavCallback(action=a, team_id=team).pack()) for a in ("card", "roster", "seasons", "stats")]
    if group == "archive":
        season = rng.choice(["2015-16", "1997-98", "1984-85", "1946-47"])
        return [Action(group, True, ArchiveNavCallback(action="season", season_id=season, decade="2010s").pack()),
                Action(group, True, ArchiveStandingsCallback(season_id=season, conf="East").pack())]
    if group == "compare":
        return [card, Action(group, True, CompareNavCallback(action="career", p1=2544, p2=201939).pack())]
    if group == "finance":
        return [Action(group, True, TeamNavCallback(action="payroll", team_id=1610612747).pack()),
                Action(group, False, "💡 Справка по статам")]
    return [Action(group, True, ScoreboardNavCallback(action="date", date_str=board_date).pack()),
            Action(group, True, ScoreboardNavCallback(action="game", date_str=board_date, game_id=game_id).pack()),
            Action(group, True, BoxScoreNavCallback(game_id=game_id, team_side="home", date_str=board_date).pack())]


def make_update(action: Action, user_id: int, update_id: int, *, bot: Bot | None = None) -> Update:
    sender = {"id": user_id, "is_bot": False, "first_name": f"Virtual{user_id}"}
    chat = {"id": user_id, "type": "private"}
    stamp = datetime.now(timezone.utc)
    if action.callback:
        message = {"message_id": 1000, "date": stamp, "chat": chat,
                   "from_user": {"id": 123456789, "is_bot": True, "first_name": "OfflineLoadBot"}, "text": "Screen"}
        payload = {"update_id": update_id, "callback_query": {
            "id": str(update_id), "chat_instance": str(user_id), "from_user": sender,
            "message": message, "data": action.payload}}
    else:
        payload = {"update_id": update_id, "message": {
            "message_id": update_id, "date": stamp, "chat": chat, "from_user": sender, "text": action.payload}}
    return Update.model_validate(payload, context={"bot": bot} if bot is not None else None)
