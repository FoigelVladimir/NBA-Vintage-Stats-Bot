"""Presentation layer for Telegram messages, tables, and adaptive layouts."""
from bot.presentation.grid_formatter import (
    MAX_GRID_WIDTH,
    RATING_METRICS_TOOLTIPS,
    format_ai_analytics_screen,
    format_player_rating_card,
    format_standings_grid,
    pad_cell,
    render_bar,
    render_table,
)
from bot.presentation.media_preview import (
    PLAYER_HEADSHOT_CDN_URL,
    TEAM_LOGO_CDN_URL,
    ZERO_WIDTH_SPACE,
    build_player_headshot_url,
    build_team_logo_url,
    build_zero_payload_preview,
    get_link_preview_options,
)

__all__ = [
    "MAX_GRID_WIDTH",
    "RATING_METRICS_TOOLTIPS",
    "format_ai_analytics_screen",
    "format_player_rating_card",
    "format_standings_grid",
    "pad_cell",
    "render_bar",
    "render_table",
    "PLAYER_HEADSHOT_CDN_URL",
    "TEAM_LOGO_CDN_URL",
    "ZERO_WIDTH_SPACE",
    "build_player_headshot_url",
    "build_team_logo_url",
    "build_zero_payload_preview",
    "get_link_preview_options",
]
