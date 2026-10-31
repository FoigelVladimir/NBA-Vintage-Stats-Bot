"""Unit tests for the prune_sync_jobs maintenance script."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import tempfile

from scripts.prune_sync_jobs import prune_jobs


def test_prune_sync_jobs_dry_run_and_apply():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        test_db = tmp / "test.sqlite"
        backup_dir = tmp / "backups"
        runtime_dir = tmp / "runtime"
        health_file = tmp / "health.json"

        # 1. Initialize test table
        conn = sqlite3.connect(test_db.as_posix())
        try:
            conn.execute(
                "CREATE TABLE sync_jobs (id INTEGER PRIMARY KEY, state TEXT, operation TEXT, updated_at TEXT)"
            )
            # Old completed -> should be pruned
            conn.execute(
                "INSERT INTO sync_jobs VALUES (1, 'completed', 'get_scoreboard', '2026-01-01 00:00:00')"
            )
            # Old failed -> should be pruned
            conn.execute(
                "INSERT INTO sync_jobs VALUES (2, 'failed', 'get_player_bio', '2026-01-01 00:00:00')"
            )
            # Old pending -> must NEVER be pruned
            conn.execute(
                "INSERT INTO sync_jobs VALUES (3, 'pending', 'get_scoreboard', '2026-01-01 00:00:00')"
            )
            # Fresh completed -> must remain
            conn.execute(
                "INSERT INTO sync_jobs VALUES (4, 'completed', 'get_game_box_score', datetime('now'))"
            )
            conn.commit()
        finally:
            conn.close()

        # 2. Test Dry-Run mode
        ret_dry = prune_jobs(
            db_path=test_db,
            retention_days=14,
            batch_size=10,
            apply=False,
            skip_backup=True,
            backup_dir=backup_dir,
            runtime_dir=runtime_dir,
            health_file=health_file,
        )
        assert ret_dry == 0

        # Verify nothing deleted in dry-run
        conn = sqlite3.connect(test_db.as_posix())
        try:
            cnt = conn.execute("SELECT count(*) FROM sync_jobs").fetchone()[0]
            assert cnt == 4
        finally:
            conn.close()

        # 3. Test Apply mode (batch_size=1 to test batch loop)
        ret_apply = prune_jobs(
            db_path=test_db,
            retention_days=14,
            batch_size=1,
            apply=True,
            skip_backup=False,
            backup_dir=backup_dir,
            runtime_dir=runtime_dir,
            health_file=health_file,
        )
        assert ret_apply == 0

        # Verify remaining records
        conn = sqlite3.connect(test_db.as_posix())
        try:
            remaining = conn.execute("SELECT id, state FROM sync_jobs ORDER BY id").fetchall()
            assert len(remaining) == 2
            assert remaining[0][0] == 3 and remaining[0][1] == "pending"
            assert remaining[1][0] == 4 and remaining[1][1] == "completed"
        finally:
            conn.close()

        # Verify backup and audit log created
        backups = list(backup_dir.glob("*.sqlite.gz"))
        logs = list(runtime_dir.glob("*.json"))
        assert len(backups) == 1
        assert len(logs) == 1
        assert backups[0].stat().st_size > 0
        assert logs[0].stat().st_size > 0
