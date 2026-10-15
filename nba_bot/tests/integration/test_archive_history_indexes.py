"""Archive DTOs must match a full scan when startup adds access paths."""
import re

import pytest
from sqlalchemy import text

from bot.database import archive_read_repository, primary_history
from bot.database.history_read_indexes import HISTORY_READ_INDEXES
from bot.services.official_analytics_service import OfficialAnalyticsService


@pytest.mark.asyncio
async def test_startup_indexes_preserve_real_archive_answers(production_writer, monkeypatch):
    from bot.database.session import get_session

    async with get_session() as session:
        indexes = (await session.execute(text(
            "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'ix_runtime_%'"
        ))).scalars().all()
    assert len(indexes) == len(HISTORY_READ_INDEXES)
    original_connect = archive_read_repository._connect
    tables = "|".join(re.escape(table) for table, _ in HISTORY_READ_INDEXES)
    clauses = r"WHERE|ORDER|GROUP|LEFT|RIGHT|INNER|CROSS|JOIN|LIMIT|UNION|NOT|INDEXED"
    pattern = re.compile(
        r"\bFROM\s+(" + tables + r")\b"
        r"(?:\s+(?:AS\s+)?(?!(?:" + clauses + r")\b)([a-z_]\w*))?",
        re.IGNORECASE,
    )

    class FullScanConnection:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, sql, *args, **kwargs):
            # Change only the access plan for the indexed tables, keeping each
            # predicate and ORDER BY exactly as the real reader sends them.
            def force_scan(match):
                alias = " " + match[2] if match[2] else ""
                return f"FROM {match[1]}{alias} NOT INDEXED"
            return self.connection.execute(pattern.sub(force_scan, sql), *args, **kwargs)

        def __getattr__(self, name):
            return getattr(self.connection, name)

    def scan_connection(*args, **kwargs):
        connection = original_connect(*args, **kwargs)
        return FullScanConnection(connection) if connection is not None else None

    def facts():
        return {
            "advanced": [archive_read_repository.get_player_archive_advanced(player, season)
                         for player in (2544, 201939) for season in ("2015-16", "Career")],
            "accolades": [OfficialAnalyticsService.get_player_career_accolades(player)
                          for player in (2544, 201939, 893)],
            "awards": [primary_history.season_awards(season)
                       for season in ("2015-16", "1997-98", "1984-85", "1946-47")],
            "draft": [archive_read_repository.get_player_archive_draft(player) for player in (2544, 201939)],
        }

    monkeypatch.setattr(archive_read_repository, "_connect", scan_connection)
    before = facts()
    monkeypatch.setattr(archive_read_repository, "_connect", original_connect)
    after = facts()
    assert before == after
    assert any(before["advanced"])
    assert any(item.mvp_count for item in before["accolades"])
    # Some early seasons legitimately have no accepted award facts.
    assert any(before["awards"])
    assert all(before["draft"])
