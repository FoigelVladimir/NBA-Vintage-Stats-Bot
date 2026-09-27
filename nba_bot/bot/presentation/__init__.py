"""Presentation layer for Telegram messages, tables, and adaptive layouts."""
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    format_standings_grid,
    pad_cell,
    render_bar,
    render_table,
)

__all__ = [
    "MAX_GRID_WIDTH",
    "format_standings_grid",
    "pad_cell",
    "render_bar",
    "render_table",
]
