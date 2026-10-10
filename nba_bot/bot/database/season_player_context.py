"""Historical participation context is served from the primary database only.

The prior JSON sidecar is intentionally not read. Until its fields are represented
in the primary DB, optional context values are unavailable.
"""

def context():
    return None

def blocked(player_id, season, season_type):
    return False

def position_for(player_id, team_id, season, season_type="Regular Season"):
    if season_type != 'Regular Season':
        return None
    if player_id < 0:
        from bot.database.archive_read_repository import _connect, _database_path, _bref_player_id
        path = _database_path()
        if path is None or not path.exists():
            return None
        connection = _connect(path)
        try:
            bref = _bref_player_id(connection, player_id)
            records = connection.execute(
                "SELECT s.position FROM candidate_player_season_stats s "
                "JOIN archive_team_season_identity t ON t.team_tricode=s.team_code AND t.season=? "
                "WHERE s.bref_player_id=? AND t.team_id=? AND s.season_end_year=? AND s.league IN ('NBA','BAA')",
                (season, bref, team_id, int(season[:4])+1)).fetchall()
            positions = {r['position'] for r in records if r['position'] and r['position'] not in ('NA','N/A')}
            return '/'.join(sorted(positions)) or None
        finally:
            connection.close()
    from bot.database.primary_history import rows
    records = rows('SELECT s.position FROM candidate_player_season_stats s '
        'JOIN archive_player_id_crosswalk p ON p.bref_player_id=s.bref_player_id '
        'JOIN archive_team_season_identity t ON t.team_tricode=s.team_code AND t.season=? '
        'WHERE p.nba_person_id=? AND p.mapping_status=? AND t.team_id=? AND s.season_end_year=? AND s.league IN (\'NBA\',\'BAA\')',
        (season,player_id,'unique_name_candidate',team_id,int(season[:4])+1))
    positions={r['position'] for r in records if r['position'] and r['position'] not in ('NA','N/A')}
    return '/'.join(sorted(positions)) or None

def last_game(player_id, season, season_type="Regular Season"):
    return None
