"""Shared keyboard helpers and compatible exports for section keyboards."""

from importlib import import_module
from typing import Any, Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.keyboards.callback_cache import pack_callback
from bot.keyboards.markup_cache import make_button
from bot.schemas.player import PlayerSearchResult


# Section keyboards import the shared helpers. Resolve their public exports only
# when requested so those imports do not start loading the sections again.
_EXPORTS_BY_MODULE = {
    "bot.archive.keyboards": (
        "ArchiveDefensiveCallback",
        "ArchiveDraftCallback",
        "ArchiveNavCallback",
        "ArchivePlayoffsCallback",
        "ArchiveRatingsCallback",
        "ArchiveRookieCallback",
        "ArchiveRosterCallback",
        "ArchiveStandingsCallback",
        "get_all_defensive_kb",
        "get_all_nba_kb",
        "get_all_rookie_kb",
        "get_all_star_kb",
        "get_archive_draft_kb",
        "get_archive_playoffs_kb",
        "get_archive_ratings_kb",
        "get_archive_roster_kb",
        "get_archive_season_kb",
        "get_archive_standings_kb",
        "get_decade_seasons_kb",
        "get_decades_kb",
        "get_season_card_kb",
    ),
    "bot.glossary.keyboards": (
        "GlossaryNavCallback",
        "get_glossary_overview_kb",
        "get_metric_detail_kb",
    ),
    "bot.players.keyboards": (
        "PlayerNavCallback",
        "get_advanced_stats_kb",
        "get_back_to_card_kb",
        "get_gamelog_kb",
        "get_player_card_kb",
        "get_seasons_paginator_kb",
    ),
    "bot.comparison.keyboards": (
        "CompareNavCallback",
        "get_compare_cancel_kb",
        "get_compare_candidates_kb",
        "get_compare_mode_kb",
        "get_compare_screen_kb",
    ),
    "bot.teams.keyboards": (
        "TEAM_EMOJIS",
        "TeamNavCallback",
        "TeamRatingsCallback",
        "get_conference_teams_kb",
        "get_standings_kb",
        "get_team_card_kb",
        "get_team_ratings_kb",
        "get_team_ratings_preseason_kb",
        "get_team_roster_kb",
        "get_team_stats_kb",
        "get_teams_hub_kb",
    ),
    "bot.live.keyboards": (
        "BoxScoreNavCallback",
        "ScoreboardNavCallback",
        "ScoreboardTeamChoiceCallback",
        "get_box_score_kb",
        "get_game_detail_kb",
        "get_scoreboard_kb",
    ),
    "bot.keyboards.common": (
        "get_main_keyboard",
        "get_main_menu_kb",
        "get_main_menu_kb_for_user",
    ),
}

_EXPORT_MODULE = {
    name: module for module, names in _EXPORTS_BY_MODULE.items() for name in names
}

__all__ = ["get_players_inline_keyboard", *_EXPORT_MODULE]


def __getattr__(name: str) -> Any:
    module = _EXPORT_MODULE.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user."""
    from bot.players.keyboards import PlayerNavCallback

    buttons: list[list[InlineKeyboardButton]] = []
    for player in players:
        if isinstance(player, dict):
            p_id = player["id"]
            name = player["full_name"]
            is_active = player.get("is_active", False)
        else:
            p_id = player.id
            name = player.full_name
            is_active = player.is_active

        badge = "🟡" if is_active is None else "🟢" if is_active else "⚪"
        button_text = f"{badge} {name}"
        buttons.append([
            make_button(
                text=button_text,
                callback_data=pack_callback(PlayerNavCallback, player_id=p_id, action="card")
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)
