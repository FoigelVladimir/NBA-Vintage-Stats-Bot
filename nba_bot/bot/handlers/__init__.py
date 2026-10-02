"""Handlers package exposing all modular routers."""
from bot.handlers.archive import router as archive_router
from bot.handlers.common import router as common_router
from bot.handlers.compare import router as compare_router
from bot.handlers.glossary import router as glossary_router
from bot.handlers.player import router as player_router
from bot.handlers.scoreboard import router as scoreboard_router
from bot.handlers.team import router as team_router

__all__ = [
    "archive_router",
    "common_router",
    "compare_router",
    "glossary_router",
    "player_router",
    "scoreboard_router",
    "team_router",
]
