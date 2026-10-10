"""Missing one impact field must not hide another confirmed field."""
import sqlite3

import pytest
from bot.database import archive_read_repository as archive


@pytest.mark.parametrize('on,differential,expected', [
    (3.1, None, {'on_court_net_rating': 3.1}),
    (None, 2.3, {'on_off_differential': 2.3}),
    (3.1, 2.3, {'on_court_net_rating': 3.1, 'on_off_differential': 2.3, 'off_court_net_rating': .8}),
])
def test_independent_fields_and_compatible_difference(monkeypatch, on, differential, expected):
    connection = sqlite3.connect(':memory:')
    connection.row_factory = sqlite3.Row
    try:
        connection.execute('CREATE TABLE bref_player_play_by_play(player_id TEXT, season TEXT, lg TEXT, team TEXT, on_court_plus_minus_per_100_poss REAL, net_plus_minus_per_100_poss REAL)')
        connection.execute('INSERT INTO bref_player_play_by_play VALUES(?,?,?,?,?,?)', ('sample', '2026', 'NBA', 'AAA', on, differential))
        monkeypatch.setattr(archive, '_bref_player_id', lambda db, pid: 'sample')
        assert archive.get_player_on_off(1, '2025-26', connection=connection) == expected
    finally:
        connection.close()


def test_career_does_not_open_seasonal_database(monkeypatch):
    def unexpected_connection():
        raise AssertionError('Career On/Off requires a separate confirmed source')
    monkeypatch.setattr(archive, '_connect', unexpected_connection)
    assert archive.get_player_on_off(1, 'Career') == {}
