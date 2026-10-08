"""Resolve archive identities using catalog names and explicit NBA name fields."""
import argparse
from collections import defaultdict
import json
import sqlite3
from import_official_guide import norm


def run(database):
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    catalogue = defaultdict(list)
    for person in db.execute('SELECT id,full_name,first_name,last_name FROM players'):
        catalogue[norm(person['full_name'])].append(dict(person))
    candidates = []
    for row in db.execute('SELECT * FROM archive_player_id_crosswalk WHERE nba_person_id IS NULL'):
        matches = catalogue[norm(row['full_name'])]
        if len(matches) == 1:
            candidates.append((dict(row), matches[0]))
    ids = [str(person['id']) for _, person in candidates]
    if not ids:
        db.close()
        return 0
    placeholders = ','.join('?' for _ in ids)
    evidence = {}
    for row in db.execute(f'''SELECT o.* FROM candidate_game_player_observation o JOIN (
        SELECT player_id,MIN(observation_id) AS observation_id FROM candidate_game_player_observation
        WHERE player_id IN ({placeholders}) AND source_id='sportsdataverse_nba'
        GROUP BY player_id) picked USING(observation_id)''', ids):
        evidence[int(row['player_id'])] = dict(row)
    accepted = 0
    for archive, person in candidates:
        if db.execute('SELECT 1 FROM archive_player_id_crosswalk WHERE nba_person_id=?',
                      (person['id'],)).fetchone():
            continue
        observation = evidence.get(person['id'])
        if not observation:
            continue
        names = json.loads(observation['raw_values_json'])
        if (norm(names.get('first_name')) != norm(person['first_name']) or
                norm(names.get('family_name')) != norm(person['last_name'])):
            continue
        # The catalog provides the historical display order; the NBA record
        # confirms both explicit name components and the official person ID.
        db.execute('''UPDATE archive_player_id_crosswalk SET nba_person_id=?,mapping_status=?,
            mapping_method=?,eoin_source_file=?,eoin_source_sha256=?,eoin_source_row=?
            WHERE bref_player_id=? AND nba_person_id IS NULL''',
            (person['id'], 'unique_name_candidate',
             'Unique archive/catalog full name; explicit NBA first_name/family_name and person_id agree',
             observation['source_file'], observation['source_sha256'], observation['source_row'],
             archive['bref_player_id']))
        accepted += 1
    db.commit()
    db.close()
    return accepted


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', required=True)
    print(run(parser.parse_args().database))
