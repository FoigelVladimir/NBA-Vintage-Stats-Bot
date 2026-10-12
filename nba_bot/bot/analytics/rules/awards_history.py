"""Season awards read only from the primary database."""
from bot.database.primary_history import season_awards as get_season_awards  # noqa: F401 - compatibility export
AWARDS_HISTORICAL_REGISTRY = {}
