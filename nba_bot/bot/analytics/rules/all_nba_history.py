"""All-NBA selections read only from the primary database."""
from bot.database.primary_history import all_nba as get_historical_all_nba_roster  # noqa: F401 - compatibility export
ALL_NBA_HISTORICAL_ROSTERS = {}
