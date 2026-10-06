"""Shortcut launcher for NBA Stats Telegram Bot with automatic venv detection."""
import asyncio
import os
import subprocess
import sys
from pathlib import Path


def _ensure_venv() -> None:
    """If required dependencies are missing from current python, re-exec via local .venv."""
    try:
        import pydantic_settings  # noqa: F401
        return
    except ImportError:
        pass

    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / ".venv" / "Scripts" / "python.exe",
        here.parent / ".venv" / "bin" / "python",
        here / ".venv" / "Scripts" / "python.exe",
        here / ".venv" / "bin" / "python",
        here / "nba_bot" / ".venv" / "Scripts" / "python.exe",
        here / "nba_bot" / ".venv" / "bin" / "python",
    ]

    for candidate in candidates:
        if candidate.exists() and candidate.resolve() != Path(sys.executable).resolve():
            cmd = [str(candidate), str(Path(__file__).resolve())] + sys.argv[1:]
            try:
                res = subprocess.run(cmd)
                sys.exit(res.returncode)
            except KeyboardInterrupt:
                sys.exit(0)


_ensure_venv()

PROJECT_ROOT = Path(__file__).resolve().parent / "nba_bot"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nba_bot.main import main

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
