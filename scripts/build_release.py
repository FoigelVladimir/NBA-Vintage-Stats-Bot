"""Build a bot-only ZIP from explicit runtime paths; databases travel separately."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

REQUIRED_FILES = (
    "nba_bot/main.py",
    "nba_bot/.env.example",
    "nba_bot/requirements-runtime.txt",
    "nba_bot/scripts/check_runtime_health.py",
    "nba_bot/scripts/import_player_missed_games.py",
    "nba_bot/scripts/backup_primary.py",
    "nba_bot/scripts/prune_sync_jobs.py",
    "nba_bot/data/sources/team-finance-thresholds.json",
    "deploy/nba-bot.service",
    "deploy/environment.example",
    "tgbot.py",
    "README.md",
    "ОПИСАНИЕ_ПРОЕКТА.txt",
    "LICENSE",
)


def release_files(root: Path) -> list[Path]:
    root = root.resolve(strict=True)
    paths = [root / name for name in REQUIRED_FILES]
    paths.extend(sorted((root / "nba_bot/bot").rglob("*.py")))
    if not any(path.name == "config.py" for path in paths):
        raise ValueError("runtime package is missing")
    for path in paths:
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("release input must be a regular file inside the project")
        if not path.is_file():
            raise ValueError("release input must be a regular file")
    return paths


def build_release(root: Path, destination: Path) -> dict:
    root = root.resolve(strict=True)
    inputs = release_files(root)
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(
            "choose a new release filename; existing releases are preserved"
        )
    if destination in inputs:
        raise ValueError("release output overlaps an input")
    destination.parent.mkdir(parents=True, exist_ok=True)
    records = []
    # Atomic publication keeps an interrupted build from looking deployable.
    with TemporaryDirectory(
        prefix="release-build-", dir=destination.parent
    ) as temporary:
        candidate = Path(temporary) / "release.zip"
        with ZipFile(candidate, "w", compression=ZIP_DEFLATED) as archive:
            for path in inputs:
                body = path.read_bytes()
                name = path.relative_to(root).as_posix()
                archive.writestr(name, body)
                records.append(
                    {
                        "path": name,
                        "bytes": len(body),
                        "sha256": hashlib.sha256(body).hexdigest(),
                    }
                )
            manifest = {"format": 1, "database_included": False, "files": records}
            archive.writestr(
                "release-manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
        with ZipFile(candidate) as archive:
            if archive.testzip() is not None:
                raise ValueError("release archive failed verification")
        candidate.replace(destination)
    return {
        "archive": str(destination),
        "files": len(records),
        "bytes": destination.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            build_release(Path(__file__).resolve().parents[1], args.output),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
