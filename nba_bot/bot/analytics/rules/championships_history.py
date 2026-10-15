"""Championship observations stored in the primary database."""
from bot.database.primary_history import rows, scoped_history_read
TEAM_CHAMPIONSHIPS = {}

def get_player_championships(player_id):
    return [str(r['champion_year']) for r in rows(
        'SELECT DISTINCT champion_year FROM historical_champion_rosters WHERE player_id=? ORDER BY champion_year',
        (player_id,))]

@scoped_history_read
def get_team_championships(team_id):
    official = rows('''SELECT f.season FROM archive_official_finals f
        LEFT JOIN archive_official_finals_resolution r USING(season)
        WHERE f.champion_team_id=? AND (f.status='accepted' OR r.season IS NOT NULL)''', (team_id,))
    if official:
        return sorted({str(int(r['season'][:4])+1) for r in official})
    years = {str(r['champion_year']) for r in rows(
        'SELECT DISTINCT champion_year FROM historical_champion_rosters WHERE team_id=?', (team_id,))}
    years.update(str(int(r['season_id'][:4])+1) for r in rows(
        'SELECT season_id FROM season_archives WHERE champion_team_id=? AND champion_name!=?',(team_id,'')))
    return sorted(years)
