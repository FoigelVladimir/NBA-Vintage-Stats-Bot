"""Handlers package exposing all modular routers."""
from bot.archive.handlers import router as archive_router
from bot.handlers.common import router as common_router
from bot.comparison.handlers import router as compare_router
from bot.glossary.handlers import router as glossary_router
from bot.players.handlers import router as player_router
from bot.live.handlers import router as scoreboard_router
from bot.teams.handlers import router as team_router

__all__ = [
    "archive_router",
    "common_router",
    "compare_router",
    "glossary_router",
    "player_router",
    "scoreboard_router",
    "team_router",
]
