"""Handlers package exposing all modular routers."""
from bot.handlers.archive import router as archive_router
from bot.handlers.common import router as common_router
from bot.handlers.player import router as player_router
from bot.handlers.team import router as team_router

__all__ = ["archive_router", "common_router", "player_router", "team_router"]
