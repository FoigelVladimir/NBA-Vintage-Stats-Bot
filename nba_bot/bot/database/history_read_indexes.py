"""Maintain non-unique access paths for optional imported archive tables."""

# Both player-season lookups and whole-season benchmark reads use the B-Ref
# indexes. Player-first indexes serve career accolades without scanning history.
HISTORY_READ_INDEXES = (
    ("bref_player_season_info", ("player_id", "lg", "season")),
    ("bref_player_season_info", ("season", "lg", "player_id")),
    ("bref_advanced", ("season", "player_id")),
    ("bref_player_play_by_play", ("season", "player_id")),
    ("historical_honors_rosters", ("player_id",)),
    ("historical_season_awards", ("player_id",)),
    ("archive_event_awards", ("player_id", "event", "season")),
    ("archive_all_star_selections", ("player_id", "season")),
    ("candidate_draft_pick", ("bref_player_id",)),
)


def ensure_history_read_indexes(connection):
    """Create available indexes during writer startup, also after a later import.

    Imported tables are optional and may arrive after schema migrations. These
    physical access paths preserve schema versions, rows and uniqueness rules.
    Operational failures propagate so startup cannot report a broken DB ready.
    """
    tables = {row[0] for row in connection.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    for table, columns in HISTORY_READ_INDEXES:
        if table not in tables:
            continue
        available = {row[1] for row in connection.exec_driver_sql(
            f'PRAGMA table_info("{table}")'
        )}
        if not set(columns) <= available:
            continue
        name = "ix_runtime_" + table + "_" + "_".join(columns)
        fields = ", ".join(f'"{column}"' for column in columns)
        connection.exec_driver_sql(
            f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ({fields})'
        )
