"""Offline dated NBA navigation membership; never import previous results."""
import argparse
import hashlib
from pathlib import Path
import re
import sqlite3
from import_official_guide import norm


def run(database, artifact, season, fetched_at):
    path = Path(artifact)
    text = path.read_text(encoding='utf-8')
    if f'{season} Regular Season Schedule' not in text:
        raise ValueError('Source does not identify the requested current season')
    navigation = text.split('L44:', 1)[1].split('L66:', 1)[0]
    groups = re.split(r'(Atlantic|Central|Southeast|Northwest|Pacific|Southwest)', navigation)
    entries = []
    for division, block in zip(groups[1::2], groups[2::2]):
        conference = 'East' if division in ('Atlantic', 'Central', 'Southeast') else 'West'
        names = re.findall(r'†([^†]+?)\ue201', block)
        if len(names) != 5:
            raise ValueError(f'Incomplete source membership: {division} ({len(names)})')
        entries.extend((name, conference) for name in names)
    if len(entries) != 30:
        raise ValueError('Expected six complete current divisions')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with sqlite3.connect(database) as db:
        teams = db.execute('SELECT id,full_name,abbreviation FROM teams').fetchall()
        accepted = []
        for name, conference in entries:
            matches = [team for team in teams if norm(team[1]) == norm(name)]
            if len(matches) != 1:
                raise ValueError(f'Unresolved official team: {name}')
            ident, full_name, abbreviation = matches[0]
            accepted.append((season, ident, full_name, abbreviation, conference,
                'https://www.nba.com/news/history-nba-champions', digest, fetched_at,
                'Dated current NBA navigation, explicit division to conference; results unknown'))
        db.execute('''CREATE TABLE IF NOT EXISTS archive_current_team_membership(
            season TEXT,team_id INTEGER,team_name TEXT,abbreviation TEXT,conference TEXT,
            source_url TEXT,source_sha256 TEXT,fetched_at TEXT,rule TEXT,
            PRIMARY KEY(season,team_id))''')
        # Reject the whole transaction on a disagreement; keep the accepted
        # snapshot intact rather than silently replacing dated membership.
        for row in accepted:
            old = db.execute('SELECT team_name,abbreviation,conference FROM archive_current_team_membership WHERE season=? AND team_id=?', row[:2]).fetchone()
            if old is not None and old != row[2:5]:
                raise ValueError(f'Conflicting accepted membership: {row[0]} / {row[1]}')
        db.executemany('INSERT OR IGNORE INTO archive_current_team_membership VALUES(?,?,?,?,?,?,?,?,?)', accepted)
    return len(accepted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for option in ('database', 'artifact', 'season', 'fetched-at'):
        parser.add_argument('--' + option, required=True)
    args = parser.parse_args()
    print(run(args.database, args.artifact, args.season, args.fetched_at))
