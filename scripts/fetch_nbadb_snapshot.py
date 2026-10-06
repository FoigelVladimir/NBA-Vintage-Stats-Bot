"""Fetch the pinned public nbadb SQLite export to ignored staging, with resume."""
from pathlib import Path
import hashlib
import sqlite3
import sys

import requests


VERSION = 238
EXPECTED_BYTES = 2_349_588_480
URL = "https://www.kaggle.com/api/v1/datasets/download/wyattowalsh/basketball"
DESTINATION = Path(__file__).resolve().parents[1] / "nba_bot/data/staging/nbadb-v238.sqlite"


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    downloaded = DESTINATION.stat().st_size if DESTINATION.exists() else 0
    if downloaded > EXPECTED_BYTES:
        raise ValueError("Staged file exceeds published size")
    if downloaded < EXPECTED_BYTES:
        with requests.get(
            URL,
            params={"filename": "nba.sqlite", "datasetVersionNumber": VERSION},
            headers={"Range": f"bytes={downloaded}-{EXPECTED_BYTES - 1}"},
            stream=True,
            timeout=(30, 90),
        ) as response:
            response.raise_for_status()
            expected_range = f"bytes {downloaded}-{EXPECTED_BYTES - 1}/{EXPECTED_BYTES}"
            if response.status_code != 206 or response.headers.get("Content-Range") != expected_range:
                raise ValueError(f"Unexpected range response: {response.status_code} {response.headers.get('Content-Range')}")
            with DESTINATION.open("ab") as output:
                next_progress = downloaded + 128 * 1024 * 1024
                for block in response.iter_content(chunk_size=4 * 1024 * 1024):
                    if block:
                        output.write(block)
                        downloaded += len(block)
                        if downloaded >= next_progress:
                            print(f"Downloaded {downloaded}/{EXPECTED_BYTES} bytes", flush=True)
                            next_progress += 128 * 1024 * 1024
    if DESTINATION.stat().st_size != EXPECTED_BYTES:
        raise ValueError("Download incomplete")
    digest = hashlib.sha256()
    with DESTINATION.open("rb") as source:
        for block in iter(lambda: source.read(4 * 1024 * 1024), b""):
            digest.update(block)
    with sqlite3.connect(f"file:{DESTINATION.as_posix()}?mode=ro", uri=True) as connection:
        check = connection.execute("PRAGMA quick_check").fetchone()[0]
        tables = connection.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    print(f"Complete: sha256={digest.hexdigest()} quick_check={check} tables={tables}")
    if check != "ok":
        sys.exit(1)


if __name__ == "__main__":
    main()
