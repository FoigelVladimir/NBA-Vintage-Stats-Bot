"""Missing participation context never falls back to the former JSON sidecar."""
from bot.database import season_player_context as ctx

def test_no_standalone_context_source_is_used():
    assert ctx.context() is None
    assert ctx.position_for(42, 1, "1950-51") is None
    assert ctx.last_game(42, "1950-51") is None
    assert ctx.blocked(42, "1950-51", "Regular Season") is False
