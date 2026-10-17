from types import SimpleNamespace

from bot.database import archive_read_repository, primary_history
from bot.services.recent_player_games import _archive_entries


def test_archive_window_keeps_order_dedup_stop_and_competition(monkeypatch):
    monkeypatch.setattr(archive_read_repository, 'get_player_season_summaries', lambda _: [
        SimpleNamespace(season_id=value) for value in ['2026-27', '2025-26', '2024-25']])
    calls = []
    def games(player, period, competition, limit):
        calls.append((player, period, competition, limit))
        return [SimpleNamespace(game_id=value) for value in {
            '2026-27': ['already_saved'], '2025-26': ['first', 'second'], '2024-25': ['older']}[period]]
    monkeypatch.setattr(primary_history, 'game_log', games)
    rows = _archive_entries(7, '2026-27', None, 'Playoffs', 3, ('already_saved',))
    assert [row.game_id for row in rows] == ['already_saved', 'first', 'second']
    assert calls == [(7, '2026-27', 'Playoffs', 3), (7, '2025-26', 'Playoffs', 3)]


def test_explicit_archive_period_never_reads_other_seasons(monkeypatch):
    def forbidden(*args):
        raise AssertionError('Explicit period must not read a career-season catalogue')
    monkeypatch.setattr(archive_read_repository, 'get_player_season_summaries', forbidden)
    calls = []
    def games(player, period, competition, limit):
        calls.append((period, competition))
        return []
    monkeypatch.setattr(primary_history, 'game_log', games)
    assert _archive_entries(7, '1946-47', '1946-47', 'Regular Season', 5, ()) == []
    assert calls == [('1946-47', 'Regular Season')]
