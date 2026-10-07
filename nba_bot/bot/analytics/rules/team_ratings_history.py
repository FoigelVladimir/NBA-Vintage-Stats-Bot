"""Historical team ratings and league context from the primary database."""
from bot.database.primary_history import rows
from bot.schemas.team import TeamAdvancedStatsDTO

def get_season_league_pace_and_ppg(season):
    records = rows('SELECT pace,lg_pts FROM season_league_context WHERE season=?', (season,))
    return (records[0]['pace'], records[0]['lg_pts']) if records else (None, None)

def calculate_historical_team_ratings(season, standings=None, use_db=True):
    return [TeamAdvancedStatsDTO.model_validate(r) for r in rows(
        'SELECT * FROM team_ratings WHERE season=? ORDER BY team_id', (season,))]
