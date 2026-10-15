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
    database_options = parser.add_mutually_exclusive_group()
    database_options.add_argument(
        "--database-copy", type=Path,
        help="Use this SQLite snapshot instead of the current working database",
    )
    database_options.add_argument(
        "--empty-database", action="store_true",
        help="Create an empty isolated schema without reading any project database",
    )
    parser.add_argument("--season-context-copy", type=Path,
                        help="Validate staged season metadata in the isolated runtime path")
    parser.add_argument("--node-manifest", type=Path, help="Save exact collected pytest cases")
    options, pytest_args = parser.parse_known_args()
    if any(arg == "--basetemp" or arg.startswith("--basetemp=") for arg in pytest_args):
        parser.error("The isolated runner manages --basetemp inside its disposable directory")
    source = Path(__file__).resolve().parents[1]
    ignored = shutil.ignore_patterns(
        ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
        ".ruff_cache", ".mypy_cache", "dist", "build",
        "staging", "backups", "device_transfer",
        ".env", ".env.*", ".aws", "cookies.txt", "*.cookie",
        "nba_bot_primary-*.zip",
        "*.db", "*.db-shm", "*.db-wal", "*.sqlite", "*.sqlite3", "*.sqlite-wal", "*.sqlite-shm", "*.sqlite3-wal", "*.sqlite3-shm", "*.log",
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
        database_files = []
        for directory, folders, files in ([] if options.empty_database else os.walk(source)):
            folders[:] = [folder for folder in folders if folder not in {
                ".git", ".venv", "venv", "__pycache__", ".aws",
                "staging", "backups", "device_transfer",
            }]
            database_files.extend(
                Path(directory) / name for name in files
                if name == "nba_bot_primary.sqlite"
            )
        working_database = source / "nba_bot" / "nba_bot_primary.sqlite"
        if options.database_copy is not None:
            database_files = [path for path in database_files if path != working_database]
            database_files.append(working_database)
        for original in database_files:
            destination = checkout / original.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            snapshot = (
                options.database_copy.resolve(strict=True)
                if options.database_copy is not None and original == working_database
                else original
            )
            with closing(sqlite3.connect(snapshot.as_uri() + "?mode=ro", uri=True)) as old:
                with closing(sqlite3.connect(destination)) as new:
                    old.backup(new)

        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment["NBA_TEST_NO_NETWORK"] = "1"
        if options.node_manifest is not None:
            environment["NBA_TEST_NODE_MANIFEST"] = str(options.node_manifest.resolve())
        else:
            environment.pop("NBA_TEST_NODE_MANIFEST", None)
        environment.pop("PYTHONPATH", None)
        environment["BOT_TOKEN"] = "123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV"
        environment["DATABASE_URL"] = "sqlite+aiosqlite:///" + (
            checkout / "nba_bot" / "nba_bot_primary.sqlite"
        ).as_posix()
        # Run the real additive startup migration against the isolated snapshot.
        # Newly introduced runtime tables must exist for direct primary reads too.
        migration = """
import asyncio
from bot.database.session import init_db, engine, write_engine
async def migrate():
    try:
        await init_db()
    finally:
        await engine.dispose()
        await write_engine.dispose()
asyncio.run(migrate())
"""
        migrated = subprocess.run([sys.executable, "-c", migration],
            cwd=checkout / "nba_bot", env=environment)
        if migrated.returncode:
            return migrated.returncode
        command = [
            sys.executable, "-m", "pytest", "-q", "--tb=short",
            "-o", "addopts=", "-p", "no:cacheprovider",
            "--basetemp", str(sandbox / "pytest"),
            *(pytest_args or ["tests"]),
        ]
        return subprocess.run(command, cwd=checkout / "nba_bot", env=environment).returncode


if __name__ == "__main__":
    sys.exit(main())
