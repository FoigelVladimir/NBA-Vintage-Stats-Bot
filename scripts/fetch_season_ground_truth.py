"""Root shortcut launcher for fetch_season_ground_truth.py with automatic venv detection."""
import os
from pathlib import Path
import subprocess
import sys


def _ensure_venv() -> None:
    """If required dependencies are missing, re-execute via project .venv."""
    try:
        import pydantic_settings  # noqa: F401
        import nba_api  # noqa: F401
        return
    except ImportError:
        pass

    here = Path(__file__).resolve().parent
    candidates = [
        here.parent / ".venv" / "Scripts" / "python.exe",
        here.parent / ".venv" / "bin" / "python",
        here.parent / "nba_bot" / ".venv" / "Scripts" / "python.exe",
        here.parent / "nba_bot" / ".venv" / "bin" / "python",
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

TARGET_SCRIPT = Path(__file__).resolve().parent.parent / "nba_bot" / "scripts" / "fetch_season_ground_truth.py"

if __name__ == "__main__":
    cmd = [sys.executable, str(TARGET_SCRIPT)] + sys.argv[1:]
    res = subprocess.run(cmd)
    sys.exit(res.returncode)
