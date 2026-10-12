"""Compatibility exports for transactional projection operations."""
from bot.database.projections.season_coverage import (
    games as games,
    certify_game_ids as certify_game_ids,
    interval_is_covered as interval_is_covered,
    publish_certified_season as publish_certified_season,
)
