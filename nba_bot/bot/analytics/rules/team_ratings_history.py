"""Historical team ratings and league context from the primary database."""
from bot.database.primary_history import rows
from bot.schemas.team import TeamAdvancedStatsDTO

def calculate_historical_team_ratings(season, standings=None, use_db=True):
    return [TeamAdvancedStatsDTO.model_validate(r) for r in rows(
        'SELECT * FROM team_ratings WHERE season=? ORDER BY team_id', (season,))]
