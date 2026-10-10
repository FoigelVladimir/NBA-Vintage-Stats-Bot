"""Keyboards package exposing all navigation layouts."""
from typing import Any, Optional, Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from bot.keyboards.archive import (
    ArchiveDefensiveCallback,
    ArchiveDraftCallback,
    ArchiveNavCallback,
    ArchivePlayoffsCallback,
    ArchiveRatingsCallback,
    ArchiveRookieCallback,
    ArchiveRosterCallback,
    ArchiveStandingsCallback,
    get_all_defensive_kb,
    get_all_nba_kb,
    get_all_rookie_kb,
    get_all_star_kb,
    get_archive_draft_kb,
    get_archive_playoffs_kb,
    get_archive_ratings_kb,
    get_archive_roster_kb,
    get_archive_season_kb,
    get_archive_standings_kb,
    get_decade_seasons_kb,
    get_decades_kb,
    get_season_card_kb,
)
from bot.keyboards.glossary import (
    GlossaryNavCallback,
    get_glossary_overview_kb,
    get_metric_detail_kb,
)
from bot.keyboards.player import (
    CompareNavCallback,
    PlayerNavCallback,
    get_advanced_stats_kb,
    get_back_to_card_kb,
    get_compare_cancel_kb,
    get_compare_candidates_kb,
    get_compare_mode_kb,
    get_compare_screen_kb,
    get_gamelog_kb,
    get_player_card_kb,
    get_player_ai_insight_kb,
    get_player_rating_kb,
    get_seasons_paginator_kb,
    get_ai_seasons_paginator_kb,
)
from bot.keyboards.team import (
    TEAM_EMOJIS,
    TeamNavCallback,
    TeamRatingsCallback,
    get_conference_teams_kb,
    get_standings_kb,
    get_team_card_kb,
    get_team_ratings_kb,
    get_team_ratings_preseason_kb,
    get_team_roster_kb,
    get_team_stats_kb,
    get_teams_hub_kb,
)
from bot.keyboards.scoreboard import (
    BoxScoreNavCallback,
    ScoreboardNavCallback,
    ScoreboardTeamChoiceCallback,
    get_box_score_kb,
    get_game_detail_kb,
    get_scoreboard_kb,
)
from bot.schemas.player import PlayerSearchResult


from bot.keyboards.common import (
    get_main_keyboard,
    get_main_menu_kb,
    get_main_menu_kb_for_user,
)


def get_players_inline_keyboard(
    players: Sequence[PlayerSearchResult | dict[str, Any]]
) -> InlineKeyboardMarkup:
    """Build an inline keyboard presenting search results to the user."""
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
            InlineKeyboardButton(
                text=button_text,
                callback_data=PlayerNavCallback(player_id=p_id, action="card").pack()
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


__all__ = [
    "get_main_keyboard",
    "get_main_menu_kb",
    "get_main_menu_kb_for_user",
    "get_players_inline_keyboard",
    "PlayerNavCallback",
    "get_player_card_kb",
    "get_player_ai_insight_kb",
    "get_player_rating_kb",
    "get_advanced_stats_kb",
    "get_seasons_paginator_kb",
    "get_ai_seasons_paginator_kb",
    "get_back_to_card_kb",
    "get_gamelog_kb",
    "TeamNavCallback",
    "TeamRatingsCallback",
    "TEAM_EMOJIS",
    "get_teams_hub_kb",
    "get_conference_teams_kb",
    "get_team_card_kb",
    "get_team_ratings_kb",
    "get_team_ratings_preseason_kb",
    "get_team_roster_kb",
    "get_team_stats_kb",
    "get_standings_kb",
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
    "CompareNavCallback",
    "get_compare_cancel_kb",
    "get_compare_candidates_kb",
    "get_compare_mode_kb",
    "get_compare_screen_kb",
    "GlossaryNavCallback",
    "get_glossary_overview_kb",
    "get_metric_detail_kb",
    "ScoreboardNavCallback",
    "ScoreboardTeamChoiceCallback",
    "get_scoreboard_kb",
    "get_game_detail_kb",
    "BoxScoreNavCallback",
    "get_box_score_kb",
]

