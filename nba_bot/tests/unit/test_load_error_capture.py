import logging

import pytest

from tests.load.application import is_screen_error


@pytest.mark.parametrize("level,message,expected", [
    (logging.ERROR, "Unexpected error in player callback", True),
    (logging.WARNING, "Optional career accolades unavailable: TimeoutError", True),
    (logging.WARNING, "Could not load standings: QueuePool limit of size 8 overflow 0 reached", True),
    (logging.WARNING, "Optional screen data unavailable: OperationalError", True),
    (logging.WARNING, "Could not load standings: database is locked", True),
    (logging.WARNING, "Optional screen data unavailable: StatsServiceUnavailableError", False),
    (logging.WARNING, "SourceBackpressure: load_fixture_missing", False),
    (logging.INFO, "TimeoutError diagnostic counter", False),
])
def test_optional_database_errors_are_counted_without_hiding_legitimate_data_gaps(level, message, expected):
    record = logging.LogRecord("bot.players.handlers", level, __file__, 1, message, (), None)
    assert is_screen_error(record) is expected
