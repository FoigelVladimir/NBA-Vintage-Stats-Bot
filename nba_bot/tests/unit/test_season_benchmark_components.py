import sqlite3
from contextlib import closing

import pytest

from bot.database.season_benchmarks import ADVANCED, _season_cached


def test_components_preserve_missing_values_totals_and_on_off_populations(tmp_path):
    path = tmp_path / 'components.sqlite'
    fields = ('games minutes points rebounds assists steals blocks turnovers '
              'offensive_rebounds defensive_rebounds personal_fouls field_goals '
              'field_goal_attempts three_pointers three_point_attempts free_throws '
              'free_throw_attempts').split()
    advanced = list(dict.fromkeys(['mp', *ADVANCED.values()]))
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE candidate_player_season_stats (bref_player_id TEXT, '
                   'season_end_year INTEGER, league TEXT, team_code TEXT, position TEXT, '
                   + ','.join(f'{name} REAL' for name in fields) + ')')
        db.execute('CREATE TABLE bref_advanced (player_id TEXT, season TEXT, lg TEXT, team TEXT, '
                   + ','.join(f'"{name}" REAL' for name in advanced) + ')')
        db.execute('CREATE TABLE bref_player_play_by_play (player_id TEXT, season TEXT, lg TEXT, '
                   'team TEXT, mp REAL, on_court_plus_minus_per_100_poss REAL, '
                   'net_plus_minus_per_100_poss REAL)')
        for pid, position, gp, mp, pts in [('a', 'PG', 10, 100, 100),
                                          ('b', 'F-C', 20, 400, 400),
                                          ('c', 'SG', 5, 50, None)]:
            row = dict.fromkeys(fields, 10)
            row.update(games=gp, minutes=mp, points=pts)
            db.execute('INSERT INTO candidate_player_season_stats VALUES ('
                       + ','.join('?' for _ in range(5 + len(fields))) + ')',
                       (pid, 2024, 'NBA', 'BOS', position, *row.values()))
        for pid, team, mp, per, ws in [('a', 'TOT', 100, 20, 4),
                                      ('a', 'BOS', 30, 90, 9),
                                      ('b', 'BOS', 100, 30, 3),
                                      ('b', 'LAL', 300, 40, 4),
                                      ('c', 'BOS', 50, 10, 2)]:
            row = dict.fromkeys(advanced)
            row.update(mp=mp, per=per, ws=ws)
            db.execute('INSERT INTO bref_advanced VALUES ('
                       + ','.join('?' for _ in range(4 + len(advanced))) + ')',
                       (pid, '2024', 'NBA', team, *row.values()))
        db.executemany('INSERT INTO bref_player_play_by_play VALUES (?,?,?,?,?,?,?)',
                       [('a', '2024', 'NBA', 'BOS', 100, 4, 2),
                        ('c', '2024', 'NBA', 'BOS', 50, 8, None)])
        db.commit()
    roles, groups = _season_cached(path.as_uri(), ('fixture', 1), 2024)
    league = groups['league']
    assert league['PTS'] is None  # Missing components cannot become zero.
    assert league['PER'] == pytest.approx((20 * 100 + 10 * 50) / 150)
    assert league['WS'] == 3  # Unique selected players, not minutes or club rows.
    assert league['On-Court Net Rating'] == pytest.approx(800 / 150)
    assert league['On/Off Differential'] == 2
    assert league['Off-Court Net Rating'] == 2  # Same player's paired components.
    assert groups['PG']['PER'] == 20 and groups['SG']['PER'] == 10
    assert roles['b'] is None and groups['C']['PER'] is None
