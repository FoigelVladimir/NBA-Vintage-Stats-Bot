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
    if player_id != 0:
        from bot.database.archive_read_repository import (
            _bref_player_id,
            _connect,
            _database_path,
        )
        path = _database_path()
        if path is None or not path.exists():
            return None
        connection = _connect(path, pooled=True)
        try:
            bref = _bref_player_id(connection, player_id)
            if not bref:
                return None
            records = connection.execute(
                "SELECT s.position FROM candidate_player_season_stats s "
                "JOIN archive_team_season_identity t ON t.team_tricode=s.team_code AND t.season=? "
                "WHERE s.bref_player_id=? AND t.team_id=? AND s.season_end_year=? AND s.league IN ('NBA','BAA')",
                (season, bref, team_id, int(season[:4])+1)).fetchall()
            positions = {r['position'] for r in records if r['position'] and r['position'] not in ('NA','N/A')}
            return '/'.join(sorted(positions)) or None
        finally:
            connection.close()
    return None


def jerseys_for(player_ids, team_id, season):
    """Same-season official box scores only; changing numbers stay unknown."""
    from bot.database.archive_read_repository import _connect
    from bot.domain.historical_evidence import unique_jersey
    connection = _connect(pooled=True)
    if connection is None:
        return {}
    try:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='nba_stats_player_boxscores'").fetchone():
            return {}
        positive_ids = [pid for pid in player_ids if pid > 0]
        if not positive_ids:
            return {}
        from collections import defaultdict
        values = defaultdict(list)
        placeholders = ','.join('?' for _ in positive_ids)
        records = connection.execute(f"SELECT person_id,jersey_num FROM nba_stats_player_boxscores WHERE person_id IN ({placeholders}) AND team_id=? AND season=? AND season_type_id='2'", (*positive_ids, team_id, int(season[:4])+1))
        for pid, jersey in records:
            values[pid].append(jersey)
        result = {}
        for pid, numbers in values.items():
            jersey = unique_jersey(numbers)
            if jersey is not None:
                result[pid] = jersey
        return result
    finally:
        connection.close()

def last_game(player_id, season, season_type="Regular Season"):
    if player_id <= 0 or season_type != "Regular Season":
        return None
    import json

    from bot.database.archive_read_repository import _bref_player_id, _connect
    connection = _connect(pooled=True)
    if connection is None:
        return None
    try:
        if not _bref_player_id(connection, player_id):
            return None
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE name='candidate_game_player_observation'").fetchone():
            return None
        prefix = f"002{int(season[:4]) % 100:02d}%"
        year = int(season[:4])+1
        # Without ANALYZE the source-only UNIQUE index scans millions of rows.
        # Use the importer's season/player index, retaining legacy DB support.
        indexed = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='index' "
            "AND tbl_name='candidate_game_player_observation' "
            "AND name='ix_candidate_game_player'"
        ).fetchone()
        hint = " INDEXED BY ix_candidate_game_player" if indexed else ""
        rows = connection.execute(
            "SELECT game_date,team_id,raw_values_json FROM candidate_game_player_observation" + hint +
            " WHERE season_end_year IN (?,?,?) AND source_id='eoin_v515' AND player_id=? "
            "AND substr('0000000000'||game_id,-10) LIKE ? "
            "AND source_competition_label='Regular Season' AND game_date IS NOT NULL "
            "AND (points>0 OR field_goals_made>0 OR rebounds>0 OR cast(minutes_raw AS REAL)>0) "
            "ORDER BY game_date DESC LIMIT 2",
            (year-1, year, year+1, str(player_id), prefix),
        ).fetchall()
        if not rows or (len(rows) > 1 and rows[0]['game_date'] == rows[1]['game_date'] and rows[0]['team_id'] != rows[1]['team_id']):
            return None
        row = rows[0]
        raw = json.loads(row['raw_values_json'])
        if raw.get('comment'):
            return None
        team = connection.execute("SELECT team_tricode FROM archive_team_season_identity WHERE season=? AND team_id=?", (season, row['team_id'])).fetchone()
        return dict(team_tri=team[0], date=row['game_date']) if team else None
    finally:
        connection.close()
