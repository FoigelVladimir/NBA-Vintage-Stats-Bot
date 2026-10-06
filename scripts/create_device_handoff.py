"""Create a local transfer archive; never include environment files or credentials."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import sqlite3
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT / "device_transfer"
    output.mkdir(exist_ok=True)
    files = []
    checks = {}
    for relative in ("nba_bot/nba_bot.db", "nba_bot/data/nba.sqlite"):
        source = ROOT / relative
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old:
            with closing(sqlite3.connect(target)) as new:
                old.backup(new)
                checks[relative] = new.execute("PRAGMA quick_check").fetchone()[0]
                if checks[relative] != "ok":
                    raise RuntimeError(f"Invalid snapshot: {relative}")
        files.append((target, relative))
    # Immutable source inputs and staged metadata, not the actively repaired validation DB.
    for name in (
        "eoinamoore-v515-Games.csv", "eoinamoore-v515-PlayerStatistics.csv",
        "eoinamoore-v515-season-appearances.jsonl", "season_player_context.json",
        "sumitrodatta-v56-Player-Totals.csv", "wilt_chamberlain_career_regular_season.json",
    ):
        relative = "nba_bot/data/staging/" + name
        source = ROOT / relative
        if source.exists():
            files.append((source, relative))
    records = []
    archive = output / "nba-device-data.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as package:
        for source, relative in files:
            digest = hashlib.sha256()
            with source.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
            records.append({"path": relative, "bytes": source.stat().st_size,
                            "sha256": digest.hexdigest()})
            package.write(source, relative)
        manifest = {"files": records, "sqlite_quick_check": checks,
                    "excluded": [".env", ".venv", "validation DBs", "old backups",
                                 "nba_bot/data/staging/nbadb-v238.sqlite (2349588480 bytes; optional source)"]}
        content = json.dumps(manifest, ensure_ascii=False, indent=2)
        package.writestr("device_data_manifest.json", content)
    (output / "device_data_manifest.json").write_text(content, encoding="utf-8")
    print(json.dumps({"archive": str(archive), "bytes": archive.stat().st_size,
                      "checks": checks}, ensure_ascii=False))


if __name__ == "__main__":
    main()
