"""Run pytest against a temporary source copy and consistent SQLite snapshots.

Usage from the repository root:
    .venv/Scripts/python.exe scripts/run_isolated_tests.py
    .venv/Scripts/python.exe scripts/run_isolated_tests.py tests/unit/test_live_and_nightly_sync.py

Some archive tests open database files relative to their source location. A copy
of the whole project isolates those tests as well as DATABASE_URL-based writes.
"""
from contextlib import closing
import argparse
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-copy", type=Path,
        help="Use this SQLite snapshot (required for archive_data tests)",
    )
    parser.add_argument("--source-database-copy", type=Path, help="Explicit source NBA SQLite snapshot")
    parser.add_argument("--season-context-copy", type=Path,
                        help="Validate staged season metadata in the isolated runtime path")
    parser.add_argument("--node-manifest", type=Path, help="Save exact collected pytest cases")
    options, pytest_args = parser.parse_known_args()
    source = Path(__file__).resolve().parents[1]
    ignored = shutil.ignore_patterns(
        ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
        "staging", "backups", "device_transfer",
        ".env", ".env.*", ".aws", "cookies.txt", "*.cookie",
        "*.db", "*.db-shm", "*.db-wal", "*.sqlite", "*.sqlite3", "*.log",
    )
    with tempfile.TemporaryDirectory(prefix="nba-bot-checks-") as temporary:
        sandbox = Path(temporary).resolve()
        if not sandbox.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise RuntimeError("Test directory is outside the temporary directory")
        checkout = sandbox / "project"
        shutil.copytree(source, checkout, ignore=ignored)
        if options.season_context_copy is not None:
            shutil.copyfile(options.season_context_copy.resolve(strict=True),
                            checkout / "nba_bot/data/season_player_context.json")
        snapshots = ((options.database_copy, checkout / "nba_bot/nba_bot.db"),
                     (options.source_database_copy, checkout / "nba_bot/data/nba.sqlite"))
        for snapshot, destination in snapshots:
            if snapshot is None:
                continue
            with closing(sqlite3.connect(snapshot.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as old:
                with closing(sqlite3.connect(destination)) as new:
                    old.backup(new)

        environment = os.environ.copy()
        environment["NBA_TEST_ISOLATED"] = "1"
        for name, (snapshot, destination) in zip(
            ("NBA_TEST_ARCHIVE_DATABASE", "NBA_TEST_ARCHIVE_SOURCE"), snapshots
        ):
            environment.pop(name, None)
            if snapshot is not None:
                environment[name] = str(destination)
        environment["PYTHONUTF8"] = "1"
        if options.node_manifest is not None:
            environment["NBA_TEST_NODE_MANIFEST"] = str(options.node_manifest.resolve())
        else:
            environment.pop("NBA_TEST_NODE_MANIFEST", None)
        environment.pop("PYTHONPATH", None)
        environment["BOT_TOKEN"] = "123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV"
        environment["DATABASE_URL"] = "sqlite+aiosqlite:///" + (
            checkout / "nba_bot" / "nba_bot.db"
        ).as_posix()
        command = [
            sys.executable, "-m", "pytest", "-q", "--tb=short",
            "-o", "addopts=", "-p", "no:cacheprovider",
            *(pytest_args or ["tests"]),
        ]
        return subprocess.run(command, cwd=checkout / "nba_bot", env=environment).returncode


if __name__ == "__main__":
    sys.exit(main())
