"""Dated historical cities from explicit NBA game team fields, offline."""
import argparse
from collections import defaultdict
import json
import re
import sqlite3
from import_official_guide import norm


def run(database):
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    identities = {(r['season'], r['team_id']): dict(r) for r in db.execute(
        'SELECT * FROM archive_team_season_identity')}
    observations = defaultdict(dict)
    for row in db.execute("SELECT * FROM candidate_game_observation WHERE source_id='eoin_v515'"):
        game_id = str(row['game_id']).lstrip('0')
        if not re.fullmatch(r'[24]\d{7}', game_id):
            continue
        yy = int(game_id[1:3])
        start = (1900 if yy >= 46 else 2000) + yy
        season = f'{start}-{(start+1)%100:02d}'
        if abs((row['season_end_year'] or 0) - (start+1)) > 1:
            continue
        raw = json.loads(row['raw_values_json'])
        for side in ('home', 'away'):
            try:
                team_id = int(raw.get(side+'teamId'))
            except (TypeError, ValueError):
                continue
            identity = identities.get((season, team_id))
            city, nickname = raw.get(side+'teamCity'), raw.get(side+'teamName')
            if not identity or not city or not nickname or norm(city+' '+nickname) != norm(identity['team_name']):
                continue
            observations[(season, team_id)][city] = (row['source_file'], row['source_sha256'], row['source_row'])
    db.execute('''CREATE TABLE IF NOT EXISTS archive_team_season_metadata(
        season TEXT,team_id INTEGER,team_name TEXT,city TEXT,source_file TEXT,
        source_sha256 TEXT,source_row INTEGER,rule TEXT,PRIMARY KEY(season,team_id))''')
    accepted = 0
    for (season, team_id), cities in observations.items():
        if len(cities) != 1:
            continue
        city, evidence = next(iter(cities.items()))
        old = db.execute('SELECT city FROM archive_team_season_metadata WHERE season=? AND team_id=?', (season,team_id)).fetchone()
        if old and old['city'] != city:
            continue
        db.execute('INSERT OR IGNORE INTO archive_team_season_metadata VALUES(?,?,?,?,?,?,?,?)',
            (season, team_id, identities[(season,team_id)]['team_name'], city, *evidence,
             'Explicit dated NBA teamCity/teamName/ID; exact archive identity; all observed cities agree'))
        accepted += 1
    db.commit()
    db.close()
    return accepted


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', required=True)
    print(run(parser.parse_args().database))
