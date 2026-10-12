"""Tests inspect the primary archive instead of deleted static catalogs."""
from bot.database.primary_history import rows


def honor_periods(award):
    return [row['season'] for row in rows(
        'SELECT DISTINCT season FROM historical_honors_rosters WHERE award_type=? ORDER BY season', (award,))]


def assert_saved_honor_identity(player):
    assert isinstance(player.player_id, int)
    name = player.full_name
    assert name and not any(token in name.casefold() for token in ('mock', 'placeholder', 'all-nba guard'))
    saved = rows('SELECT player_id FROM historical_honors_rosters WHERE player_name=?', (name,))
    assert any((row['player_id'] or 0) == player.player_id for row in saved), name
    # A missing crosswalk stays zero and must never become a guessed NBA ID.
    if player.player_id == 0:
        assert any(row['player_id'] in (None, 0) for row in saved)


def assert_saved_all_star_identity(player):
    assert isinstance(player.player_id, int) and player.full_name
    if player.player_id < 0:
        saved = rows('SELECT player_id FROM archive_all_star_selections WHERE player_name=?', (player.full_name,))
        assert any(row['player_id'] == player.player_id for row in saved)
