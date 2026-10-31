"""Safe offline and maintenance batch pruning for the sync_jobs queue table.

Features:
- Safe by default: runs in --dry-run unless --apply is explicitly specified.
- Single-Writer invariant: verifies runtime-health.json to prevent concurrent writes with active bot.
- Disk space preflight: verifies at least 3 GB of free disk space before mutation.
- Compressed backup: creates .sqlite.gz before applying modifications.
- Batched deletion: deletes in chunks (default 500) with explicit transactions to avoid WAL bloat.
- Audit & rollback logging: records deleted job metadata into data/runtime/prune-sync-jobs-<timestamp>.json.
- WAL truncation: runs PRAGMA wal_checkpoint(TRUNCATE) after completion.
- VACUUM is explicitly forbidden to prevent disk spikes and long blocking locks.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import sys


def get_default_paths() -> tuple[Path, Path, Path, Path]:
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    db_path = repo_root / "nba_bot" / "nba_bot_primary.sqlite"
    backup_dir = repo_root / "nba_bot" / "data" / "backups"
    runtime_dir = repo_root / "nba_bot" / "data" / "runtime"
    health_file = repo_root / "nba_bot" / "data" / "runtime-health.json"
    return db_path, backup_dir, runtime_dir, health_file


def check_active_bot_process(health_file: Path) -> bool:
    """Check if bot appears actively running via heartbeat timestamp."""
    if not health_file.is_file():
        return False
    try:
        data = json.loads(health_file.read_text(encoding="utf-8"))
        heartbeat_str = data.get("heartbeat") or data.get("timestamp") or ""
        if not heartbeat_str:
            return False
        # Remove trailing Z if present for ISO parsing
        if heartbeat_str.endswith("Z"):
            heartbeat_str = heartbeat_str[:-1] + "+00:00"
        hb_time = datetime.fromisoformat(heartbeat_str)
        now = datetime.now(timezone.utc)
        diff_seconds = abs((now - hb_time).total_seconds())
        # If heartbeat was updated within the last 180 seconds, process is likely active
        return diff_seconds < 180
    except Exception:
        return False


def verify_free_disk_space(path: Path, min_bytes: int = 3 * 1024 * 1024 * 1024) -> tuple[bool, int]:
    stat = shutil.disk_usage(path.parent if path.exists() else path.parent.parent)
    return stat.free >= min_bytes, stat.free


def create_compressed_backup(source_db: Path, backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"prune_backup_{timestamp}.sqlite.gz"

    print(f"[Backup] Creating streaming compressed backup to {backup_path.name}...")
    with open(source_db, "rb") as f_in, gzip.open(backup_path, "wb", compresslevel=1) as gz_out:
        shutil.copyfileobj(f_in, gz_out, length=1024 * 1024)

    print(f"[Backup] Completed: {backup_path.stat().st_size:,} bytes.")
    return backup_path


def prune_jobs(
    db_path: Path,
    retention_days: int,
    batch_size: int,
    apply: bool,
    skip_backup: bool,
    backup_dir: Path,
    runtime_dir: Path,
    health_file: Path,
) -> int:
    if not db_path.is_file():
        print(f"Error: Database file not found at {db_path}", file=sys.stderr)
        return 1

    cutoff_param = f"-{retention_days} days"

    # Preflight check: active bot process
    if apply and check_active_bot_process(health_file):
        print(
            "Error: Single-Writer invariant violation! Active bot heartbeat detected in runtime-health.json.\n"
            "Please stop the bot process before running with --apply.",
            file=sys.stderr,
        )
        return 1

    # Preflight check: disk space
    if apply and not skip_backup:
        has_space, free_bytes = verify_free_disk_space(db_path)
        if not has_space:
            print(
                f"Error: Insufficient disk space ({free_bytes / (1024**3):.2f} GB free). "
                f"At least 3.0 GB required for backup and operation.",
                file=sys.stderr,
            )
            return 1

    conn = sqlite3.connect(db_path.as_posix())
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Count candidates
        cur.execute(
            """
            SELECT state, count(*) as cnt 
            FROM sync_jobs 
            WHERE state IN ('completed', 'failed') 
              AND updated_at < datetime('now', ?)
            GROUP BY state
            """,
            (cutoff_param,),
        )
        counts = {row["state"]: row["cnt"] for row in cur.fetchall()}
        total_candidates = sum(counts.values())

        print(f"[Prune Inspection] Cutoff: updated_at < datetime('now', '{cutoff_param}')")
        print(f"  - Completed jobs older than {retention_days} days: {counts.get('completed', 0):,}")
        print(f"  - Failed jobs older than {retention_days} days:    {counts.get('failed', 0):,}")
        print(f"  - Total eligible for pruning:                     {total_candidates:,}")

        if not apply:
            print("\n[DRY RUN] No changes applied. Use --apply to execute deletion.")
            return 0

        if total_candidates == 0:
            print("\n[Done] 0 jobs eligible for pruning. Table is clean.")
            return 0

        # Backup creation
        if not skip_backup:
            create_compressed_backup(db_path, backup_dir)

        # Batch deletion
        deleted_records: list[dict[str, str | int]] = []
        total_deleted = 0
        runtime_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        log_path = runtime_dir / f"prune-sync-jobs-{timestamp}.json"

        print(f"[Pruning] Deleting {total_candidates} records in batches of {batch_size}...")

        while True:
            cur.execute(
                """
                SELECT id, state, operation, updated_at
                FROM sync_jobs 
                WHERE state IN ('completed', 'failed') 
                  AND updated_at < datetime('now', ?)
                LIMIT ?
                """,
                (cutoff_param, batch_size),
            )
            rows = cur.fetchall()
            if not rows:
                break

            ids = [r["id"] for r in rows]
            for r in rows:
                deleted_records.append({
                    "id": r["id"],
                    "state": r["state"],
                    "operation": r["operation"],
                    "updated_at": str(r["updated_at"]),
                })

            placeholders = ",".join("?" for _ in ids)
            cur.execute(f"DELETE FROM sync_jobs WHERE id IN ({placeholders})", ids)
            conn.commit()
            total_deleted += len(ids)
            print(f"  - Deleted batch of {len(ids)} rows (cumulative: {total_deleted}/{total_candidates})")

        # Save rollback log
        log_path.write_text(
            json.dumps(
                {
                    "timestamp": timestamp,
                    "retention_days": retention_days,
                    "total_deleted": total_deleted,
                    "records": deleted_records,
                },
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print(f"[Audit] Rollback / audit log saved to {log_path.name}.")

        # WAL Truncate checkpoint (no VACUUM)
        print("[WAL] Checkpointing WAL journal (TRUNCATE)...")
        cur.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        checkpoint_res = cur.fetchall()
        print(f"[Success] Successfully pruned {total_deleted} jobs from sync_jobs.")
        return 0
    finally:
        conn.close()


def main() -> int:
    default_db, default_backup_dir, default_runtime_dir, default_health = get_default_paths()

    parser = argparse.ArgumentParser(
        description="Safe batch pruning for historical completed/failed sync_jobs queue records."
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=default_db,
        help=f"Path to SQLite database (default: {default_db})",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=14,
        help="Delete completed/failed jobs updated older than N days ago (default: 14)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Batch size for transactional chunk deletions (default: 500)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply deletions to database (default is dry-run)",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="Skip creating compressed backup before applying (testing only)",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=default_backup_dir,
        help="Directory to store compressed backups",
    )
    parser.add_argument(
        "--runtime-dir",
        type=Path,
        default=default_runtime_dir,
        help="Directory to store pruning audit logs",
    )

    args = parser.parse_args()

    return prune_jobs(
        db_path=args.database,
        retention_days=args.retention_days,
        batch_size=args.batch_size,
        apply=args.apply,
        skip_backup=args.skip_backup,
        backup_dir=args.backup_dir,
        runtime_dir=args.runtime_dir,
        health_file=default_health,
    )


if __name__ == "__main__":
    sys.exit(main())
